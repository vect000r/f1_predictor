import logging
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from predictor.db.models import Race, RaceSession, SessionResult
from predictor.domain import DataSource, SessionKind
from predictor.ingest.common import IngestResult, upsert_by_unique
from predictor.ingest.openf1_drivers import DriverKey
from predictor.sources.openf1 import OpenF1SessionResult, format_lap_time

logger = logging.getLogger(__name__)

QUALIFYING_COLUMNS = ("q1", "q2", "q3")


def result_status(result: OpenF1SessionResult) -> str | None:
    if result.dsq:
        return "Disqualified"
    if result.dns:
        return "Did not start"
    if result.dnf:
        return "Retired"
    return "Finished" if result.position is not None else None


def result_position_text(result: OpenF1SessionResult) -> str:
    if result.dsq:
        return "D"
    if result.dns:
        return "W"
    if result.dnf:
        return "R"
    return "N" if result.position is None else str(result.position)


def qualifying_times(result: OpenF1SessionResult) -> dict[str, str | None]:
    times: dict[str, str | None] = dict.fromkeys(QUALIFYING_COLUMNS)
    for column, seconds in zip(QUALIFYING_COLUMNS, result.durations, strict=False):
        times[column] = format_lap_time(seconds)
    return times


def openf1_values(result: OpenF1SessionResult, key: DriverKey, kind: SessionKind) -> dict[str, Any]:
    times = qualifying_times(result) if kind is SessionKind.QUALIFYING else {}
    return {
        "constructor_id": key.constructor_id,
        "car_number": result.driver_number,
        "position": result.position,
        "position_text": result_position_text(result),
        "grid": None,
        "points": result.points,
        "status": result_status(result),
        "laps": result.laps,
        "source": DataSource.OPENF1,
        **times,
    }


def has_jolpica_rows(db: Session, race_session: RaceSession) -> bool:
    return (
        db.scalars(
            select(SessionResult.id)
            .where(
                SessionResult.session_id == race_session.id,
                SessionResult.source == DataSource.JOLPICA,
            )
            .limit(1)
        ).first()
        is not None
    )


def upsert_openf1_row(
    db: Session, race_session: RaceSession, driver_id: str, values: Mapping[str, Any], now: datetime
) -> IngestResult:
    keys = {"session_id": race_session.id, "driver_id": driver_id}
    existing = db.scalars(select(SessionResult).filter_by(**keys)).one_or_none()
    stamp = existing.updated_at if existing is not None else now
    row, changed = upsert_by_unique(db, SessionResult, keys, {**values, "updated_at": stamp})
    if changed and existing is not None:
        row.updated_at = now
        db.flush()
    return IngestResult(int(changed))


def ingest_openf1_results(
    db: Session,
    race: Race,
    kind: SessionKind,
    results: Sequence[OpenF1SessionResult],
    driver_map: Mapping[int, DriverKey],
    now: datetime | None = None,
) -> IngestResult:
    race_session = next((session for session in race.sessions if session.kind is kind), None)
    if race_session is None or has_jolpica_rows(db, race_session):
        return IngestResult()
    stamp = now or datetime.now(UTC)
    unmapped = sorted(
        result.driver_number for result in results if result.driver_number not in driver_map
    )
    if unmapped:
        logger.warning("skipping unmapped OpenF1 driver numbers: %s", unmapped)
    total = IngestResult()
    for result in results:
        key = driver_map.get(result.driver_number)
        if key is not None:
            values = openf1_values(result, key, kind)
            total += upsert_openf1_row(db, race_session, key.driver_id, values, stamp)
    return total
