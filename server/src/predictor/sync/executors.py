from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from predictor.ingest.common import IngestResult
from predictor.ingest.schedule import upsert_schedule
from predictor.ingest.standings import upsert_constructor_standings, upsert_driver_standings
from predictor.settings import Settings
from predictor.sources.jolpica import JolpicaClient
from predictor.sources.openf1 import OpenF1Client
from predictor.sync.plan import SyncTask, TaskKind


@dataclass(frozen=True)
class ExecutionContext:
    session: Session
    jolpica: JolpicaClient
    openf1: OpenF1Client
    settings: Settings
    now: datetime


Executor = Callable[[ExecutionContext, SyncTask], IngestResult]


def require_round(task: SyncTask) -> tuple[int, int]:
    if task.season is None or task.round is None:
        raise ValueError(f"task {task.key} needs a season and a round")
    return task.season, task.round


def require_season(task: SyncTask) -> int:
    if task.season is None:
        raise ValueError(f"task {task.key} needs a season")
    return task.season


def run_schedule_current(context: ExecutionContext, task: SyncTask) -> IngestResult:
    races = context.jolpica.current_schedule()
    return upsert_schedule(context.session, races, context.settings.min_season)


def run_schedule_season(context: ExecutionContext, task: SyncTask) -> IngestResult:
    races = context.jolpica.schedule(require_season(task))
    return upsert_schedule(context.session, races, context.settings.min_season)


def run_standings(context: ExecutionContext, task: SyncTask) -> IngestResult:
    season, round_number = require_round(task)
    min_season = context.settings.min_season
    drivers = context.jolpica.driver_standings(season, round_number)
    constructors = context.jolpica.constructor_standings(season, round_number)
    return upsert_driver_standings(context.session, drivers, min_season) + (
        upsert_constructor_standings(context.session, constructors, min_season)
    )


EXECUTORS: Mapping[TaskKind, Executor] = {
    TaskKind.SCHEDULE_CURRENT: run_schedule_current,
    TaskKind.SCHEDULE_SEASON: run_schedule_season,
    TaskKind.STANDINGS: run_standings,
}
