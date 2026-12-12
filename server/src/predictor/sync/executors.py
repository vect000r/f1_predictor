import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from predictor.db.models import Race
from predictor.domain import SessionKind
from predictor.inference.releases import refresh_model
from predictor.ingest.cancellations import apply_cancellations
from predictor.ingest.common import IngestResult
from predictor.ingest.openf1 import ingest_openf1_results
from predictor.ingest.openf1_drivers import build_driver_map
from predictor.ingest.openf1_races import find_openf1_session, match_race
from predictor.ingest.qualifying import upsert_qualifying
from predictor.ingest.results import find_race_session, upsert_race_results
from predictor.ingest.schedule import upsert_schedule
from predictor.ingest.standings import upsert_constructor_standings, upsert_driver_standings
from predictor.ingest.telemetry import ingest_telemetry
from predictor.settings import Settings
from predictor.sources.http import SourceError
from predictor.sources.jolpica import JolpicaClient, JolpicaQualifying, JolpicaResult
from predictor.sources.openf1 import OpenF1Client
from predictor.sync.plan import SyncTask, TaskKind


@dataclass(frozen=True)
class ExecutionContext:
    session: Session
    jolpica: JolpicaClient
    openf1: OpenF1Client
    settings: Settings
    now: datetime


logger = logging.getLogger(__name__)

Executor = Callable[[ExecutionContext, SyncTask], IngestResult]


def require_round(task: SyncTask) -> tuple[int, int]:
    if task.season is None or task.round is None:
        raise ValueError(f"task {task.key} needs a season and a round")
    return task.season, task.round


def require_season(task: SyncTask) -> int:
    if task.season is None:
        raise ValueError(f"task {task.key} needs a season")
    return task.season


def apply_openf1_cancellations(context: ExecutionContext, season: int) -> IngestResult:
    try:
        meetings = context.openf1.meetings(season)
        sessions = context.openf1.sessions(season)
    except SourceError as error:
        logger.warning("openf1 cancellations skipped: %s", type(error).__name__)
        return IngestResult()
    return apply_cancellations(context.session, season, meetings, sessions)


def run_schedule_current(context: ExecutionContext, task: SyncTask) -> IngestResult:
    races = context.jolpica.current_schedule()
    min_season = context.settings.min_season
    result = upsert_schedule(context.session, races, min_season)
    seasons = {race.season for race in races if race.season >= min_season}
    for season in sorted(seasons):
        result += apply_openf1_cancellations(context, season)
    return result


def run_schedule_season(context: ExecutionContext, task: SyncTask) -> IngestResult:
    races = context.jolpica.schedule(require_season(task))
    return upsert_schedule(context.session, races, context.settings.min_season)


def store_standings(context: ExecutionContext, season: int, round_number: int) -> IngestResult:
    min_season = context.settings.min_season
    drivers = context.jolpica.driver_standings(season, round_number)
    constructors = context.jolpica.constructor_standings(season, round_number)
    return upsert_driver_standings(context.session, drivers, min_season) + (
        upsert_constructor_standings(context.session, constructors, min_season)
    )


def run_standings(context: ExecutionContext, task: SyncTask) -> IngestResult:
    season, round_number = require_round(task)
    return store_standings(context, season, round_number)


def fetch_jolpica_rows(
    jolpica: JolpicaClient, kind: SessionKind, season: int, round_number: int | None
) -> Sequence[JolpicaResult | JolpicaQualifying]:
    if kind is SessionKind.QUALIFYING:
        return jolpica.qualifying(season, round_number)
    if kind is SessionKind.SPRINT:
        return jolpica.sprint_results(season, round_number)
    if kind is SessionKind.RACE:
        return jolpica.race_results(season, round_number)
    raise ValueError(f"no results are stored for {kind}")


def store_jolpica_rows(
    context: ExecutionContext, kind: SessionKind, rows: Sequence[JolpicaResult | JolpicaQualifying]
) -> IngestResult:
    min_season = context.settings.min_season
    if kind is SessionKind.QUALIFYING:
        return upsert_qualifying(context.session, rows, min_season, context.now)
    return upsert_race_results(context.session, kind, rows, min_season, context.now)


def find_stored_race(context: ExecutionContext, season: int, round_number: int) -> Race | None:
    return context.session.scalars(
        select(Race).where(Race.season == season, Race.round == round_number)
    ).one_or_none()


def openf1_session_key(context: ExecutionContext, race: Race, kind: SessionKind) -> int | None:
    sessions = context.openf1.sessions(race.season)
    for meeting_key in sorted({session.meeting_key for session in sessions}):
        matched = match_race(context.session, race.season, meeting_key, sessions)
        if matched is not None and matched.id == race.id:
            found = find_openf1_session(sessions, meeting_key, kind)
            return found.session_key if found else None
    return None


def run_openf1_fallback(
    context: ExecutionContext, season: int, round_number: int, kind: SessionKind
) -> IngestResult:
    race = find_stored_race(context, season, round_number)
    session_key = openf1_session_key(context, race, kind) if race else None
    if race is None or session_key is None:
        return IngestResult()
    results = context.openf1.session_results(session_key)
    drivers = context.openf1.drivers(session_key)
    driver_map = build_driver_map(context.session, season, drivers)
    return ingest_openf1_results(context.session, race, kind, results, driver_map, context.now)


def run_session_results(context: ExecutionContext, task: SyncTask) -> IngestResult:
    season, round_number = require_round(task)
    if task.session_kind is None:
        raise ValueError(f"task {task.key} needs a session kind")
    kind = task.session_kind
    try:
        rows = fetch_jolpica_rows(context.jolpica, kind, season, round_number)
    except SourceError as error:
        logger.warning("jolpica %s failed: %s", task.key, type(error).__name__)
        return run_openf1_fallback(context, season, round_number, kind)
    if not rows:
        return try_openf1_fallback(context, season, round_number, kind)
    return store_jolpica_rows(context, kind, rows)


def try_openf1_fallback(
    context: ExecutionContext, season: int, round_number: int, kind: SessionKind
) -> IngestResult:
    try:
        return run_openf1_fallback(context, season, round_number, kind)
    except SourceError as error:
        logger.warning("openf1 fallback skipped: %s", type(error).__name__)
        return IngestResult()


def run_round_corrections(context: ExecutionContext, task: SyncTask) -> IngestResult:
    season, round_number = require_round(task)
    kinds = [SessionKind.QUALIFYING]
    if find_race_session(context.session, season, round_number, SessionKind.SPRINT):
        kinds.append(SessionKind.SPRINT)
    kinds.append(SessionKind.RACE)
    result = IngestResult()
    for kind in kinds:
        rows = fetch_jolpica_rows(context.jolpica, kind, season, round_number)
        result += store_jolpica_rows(context, kind, rows)
    return result + store_standings(context, season, round_number)


def run_season_full(context: ExecutionContext, task: SyncTask) -> IngestResult:
    season = require_season(task)
    jolpica = context.jolpica
    result = upsert_schedule(context.session, jolpica.schedule(season), context.settings.min_season)
    rounds: set[int] = set()
    for kind in (SessionKind.QUALIFYING, SessionKind.SPRINT, SessionKind.RACE):
        rows = fetch_jolpica_rows(jolpica, kind, season, None)
        result += store_jolpica_rows(context, kind, rows)
        if kind is SessionKind.RACE:
            rounds = {row.round for row in rows}
    for round_number in sorted(rounds):
        result += store_standings(context, season, round_number)
    return result


def run_telemetry(context: ExecutionContext, task: SyncTask) -> IngestResult:
    season, round_number = require_round(task)
    if task.session_type is None:
        raise ValueError(f"task {task.key} needs a session type")
    race = find_stored_race(context, season, round_number)
    if race is None:
        return IngestResult()
    return ingest_telemetry(context.session, context.openf1, race, task.session_type, context.now)


def run_model_refresh(context: ExecutionContext, task: SyncTask) -> IngestResult:
    return IngestResult(int(refresh_model(context.settings)))


EXECUTORS: Mapping[TaskKind, Executor] = {
    TaskKind.SCHEDULE_CURRENT: run_schedule_current,
    TaskKind.SCHEDULE_SEASON: run_schedule_season,
    TaskKind.STANDINGS: run_standings,
    TaskKind.SESSION_RESULTS: run_session_results,
    TaskKind.ROUND_CORRECTIONS: run_round_corrections,
    TaskKind.SEASON_FULL: run_season_full,
    TaskKind.TELEMETRY: run_telemetry,
    TaskKind.MODEL_REFRESH: run_model_refresh,
}
