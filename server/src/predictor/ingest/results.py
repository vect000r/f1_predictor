import logging
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from predictor.db.models import Race, RaceSession, SessionResult
from predictor.domain import DataSource, SessionKind
from predictor.ingest.common import (
    IngestResult,
    upsert_by_unique,
    upsert_constructor,
    upsert_driver,
)
from predictor.sources.jolpica import JolpicaConstructor, JolpicaDriver, JolpicaResult

logger = logging.getLogger(__name__)

RACE_RESULT_KINDS = (SessionKind.RACE, SessionKind.SPRINT)


@dataclass(frozen=True)
class SessionRow:
    driver: JolpicaDriver
    constructor: JolpicaConstructor
    values: Mapping[str, Any]


def upsert_session_result(
    db: Session,
    race_session: RaceSession,
    entry: SessionRow,
    existing: SessionResult | None,
    now: datetime,
) -> IngestResult:
    stamp = existing.updated_at if existing is not None else now
    values = {
        **entry.values,
        "constructor_id": entry.constructor.id,
        "source": DataSource.JOLPICA,
        "updated_at": stamp,
    }
    keys = {"session_id": race_session.id, "driver_id": entry.driver.id}
    row, changed = upsert_by_unique(db, SessionResult, keys, values)
    if changed and existing is not None:
        row.updated_at = now
        db.flush()
    return IngestResult(int(changed))


def replace_session_rows(
    db: Session, race_session: RaceSession, rows: Sequence[SessionRow], now: datetime
) -> IngestResult:
    existing = {
        row.driver_id: row
        for row in db.scalars(
            select(SessionResult).where(SessionResult.session_id == race_session.id)
        )
    }
    result = IngestResult()
    for entry in rows:
        result += upsert_driver(db, entry.driver)
        result += upsert_constructor(db, entry.constructor)
        result += upsert_session_result(db, race_session, entry, existing.get(entry.driver.id), now)
    kept = {entry.driver.id for entry in rows}
    stale = [row for driver_id, row in existing.items() if driver_id not in kept]
    for row in stale:
        db.delete(row)
    db.flush()
    return result + IngestResult(len(stale))


def result_values(result: JolpicaResult) -> dict[str, Any]:
    return {
        "car_number": result.car_number,
        "position": result.position,
        "position_text": result.position_text,
        "grid": result.grid,
        "points": result.points,
        "status": result.status,
        "laps": result.laps,
    }


def find_race_session(
    db: Session, season: int, round_number: int, kind: SessionKind
) -> RaceSession | None:
    return db.scalars(
        select(RaceSession)
        .join(Race, Race.id == RaceSession.race_id)
        .where(Race.season == season, Race.round == round_number, RaceSession.kind == kind)
    ).one_or_none()


def upsert_race_results(
    db: Session,
    kind: SessionKind,
    rows: Sequence[JolpicaResult],
    min_season: int,
    now: datetime | None = None,
) -> IngestResult:
    if kind not in RACE_RESULT_KINDS:
        raise ValueError("kind must be race or sprint")
    stamp = now or datetime.now(UTC)
    groups: dict[tuple[int, int], list[JolpicaResult]] = defaultdict(list)
    for row in rows:
        if row.season >= min_season:
            groups[(row.season, row.round)].append(row)
    result = IngestResult()
    for (season, round_number), group in groups.items():
        race_session = find_race_session(db, season, round_number, kind)
        if race_session is None:
            logger.warning(
                "skipping %s results for season %s round %s: session not stored",
                kind,
                season,
                round_number,
            )
            continue
        entries = [SessionRow(row.driver, row.constructor, result_values(row)) for row in group]
        result += replace_session_rows(db, race_session, entries, stamp)
    return result
