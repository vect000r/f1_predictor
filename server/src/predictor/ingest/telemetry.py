from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import datetime
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from predictor.db.models import PracticeAggregate, Race, SessionWeatherSummary
from predictor.ingest.common import IngestResult, upsert_by_unique
from predictor.ingest.openf1_drivers import keys_by_car_number
from predictor.ingest.openf1_races import match_race
from predictor.model.telemetry import SessionAggregates, StintPace, session_aggregates
from predictor.sources.openf1 import OpenF1Client, OpenF1Session


def find_telemetry_session(
    db: Session, race: Race, sessions: Sequence[OpenF1Session], session_type: str
) -> OpenF1Session | None:
    for meeting_key in sorted({session.meeting_key for session in sessions}):
        matched = match_race(db, race.season, meeting_key, sessions)
        if matched is None or matched.id != race.id:
            continue
        for session in sessions:
            if (
                session.meeting_key == meeting_key
                and session.session_type == session_type
                and not session.is_cancelled
            ):
                return session
    return None


def driver_ids_by_number(db: Session, season: int, numbers: Sequence[int]) -> dict[int, str]:
    keys = keys_by_car_number(db, season - 1, numbers) | keys_by_car_number(db, season, numbers)
    return {number: key.driver_id for number, key in keys.items()}


def stint_values(pace: StintPace) -> dict[str, Any]:
    return {
        "compound": pace.compound,
        "laps": pace.laps,
        "intercept_ms": pace.intercept_ms,
        "slope_ms_per_lap": pace.slope_ms_per_lap,
        "tyre_age_start": pace.tyre_age_start,
        "tyre_age_end": pace.tyre_age_end,
    }


def store_drivers(
    db: Session,
    race_id: int,
    session_type: str,
    found: SessionAggregates,
    ids: Mapping[int, str],
) -> int:
    stints: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
    for pace in found.stints:
        stints[pace.driver_number].append(stint_values(pace))
    changed = 0
    stored = []
    for number, values in found.drivers.items():
        if number not in ids:
            continue
        keys = {"race_id": race_id, "session_type": session_type, "driver_id": ids[number]}
        columns = asdict(values) | {"stints": stints.get(number, [])}
        _, row_changed = upsert_by_unique(db, PracticeAggregate, keys, columns)
        changed += int(row_changed)
        stored.append(ids[number])
    if stored:
        removed = db.execute(
            delete(PracticeAggregate).where(
                PracticeAggregate.race_id == race_id,
                PracticeAggregate.session_type == session_type,
                PracticeAggregate.driver_id.not_in(stored),
            )
        )
        changed += removed.rowcount
    return changed


def ingest_telemetry(
    db: Session, openf1: OpenF1Client, race: Race, session_type: str, now: datetime
) -> IngestResult:
    session = find_telemetry_session(db, race, openf1.sessions(race.season), session_type)
    if session is None or session.date_end > now:
        return IngestResult()
    found = session_aggregates(openf1, session.session_key, session_type)
    ids = driver_ids_by_number(db, race.season, list(found.drivers))
    changed = store_drivers(db, race.id, session_type, found, ids)
    if found.weather:
        keys = {"race_id": race.id, "session_type": session_type}
        _, weather_changed = upsert_by_unique(
            db, SessionWeatherSummary, keys, asdict(found.weather)
        )
        changed += int(weather_changed)
    return IngestResult(changed)
