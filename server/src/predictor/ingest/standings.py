from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from predictor.db.models import Base, ConstructorStanding, DriverStanding, Season
from predictor.ingest.common import (
    IngestResult,
    upsert_by_id,
    upsert_by_unique,
    upsert_constructor,
    upsert_driver,
)
from predictor.sources.jolpica import JolpicaConstructorStanding, JolpicaDriverStanding


def group_by_round[Row: (JolpicaDriverStanding, JolpicaConstructorStanding)](
    rows: Sequence[Row], min_season: int
) -> dict[tuple[int, int], list[Row]]:
    groups: dict[tuple[int, int], list[Row]] = defaultdict(list)
    for row in rows:
        if row.season >= min_season:
            groups[(row.season, row.round)].append(row)
    return groups


def replace_standings(
    db: Session,
    model: type[Base],
    season: int,
    round_number: int,
    key_name: str,
    entries: Mapping[str, Mapping[str, Any]],
) -> IngestResult:
    result = IngestResult()
    for key, values in entries.items():
        keys = {"season": season, "round": round_number, key_name: key}
        _, changed = upsert_by_unique(db, model, keys, values)
        result += IngestResult(int(changed))
    stored = db.scalars(
        select(model).where(model.season == season, model.round == round_number)
    ).all()
    stale = [row for row in stored if getattr(row, key_name) not in entries]
    for row in stale:
        db.delete(row)
    db.flush()
    return result + IngestResult(len(stale))


def driver_entries(rows: Sequence[JolpicaDriverStanding], db: Session) -> dict[str, dict[str, Any]]:
    entries = {}
    for row in rows:
        upsert_driver(db, row.driver)
        if row.constructor is not None:
            upsert_constructor(db, row.constructor)
        entries[row.driver.id] = {
            "constructor_id": row.constructor.id if row.constructor else None,
            "position": row.position,
            "points": row.points,
            "wins": row.wins,
        }
    return entries


def constructor_entries(
    rows: Sequence[JolpicaConstructorStanding], db: Session
) -> dict[str, dict[str, Any]]:
    entries = {}
    for row in rows:
        upsert_constructor(db, row.constructor)
        entries[row.constructor.id] = {
            "position": row.position,
            "points": row.points,
            "wins": row.wins,
        }
    return entries


def upsert_driver_standings(
    db: Session, rows: Sequence[JolpicaDriverStanding], min_season: int
) -> IngestResult:
    return upsert_standings(db, rows, min_season, DriverStanding, "driver_id", driver_entries)


def upsert_constructor_standings(
    db: Session, rows: Sequence[JolpicaConstructorStanding], min_season: int
) -> IngestResult:
    return upsert_standings(
        db, rows, min_season, ConstructorStanding, "constructor_id", constructor_entries
    )


def upsert_standings(
    db: Session,
    rows: Sequence[Any],
    min_season: int,
    model: type[Base],
    key_name: str,
    build_entries: Callable[[Sequence[Any], Session], dict[str, dict[str, Any]]],
) -> IngestResult:
    result = IngestResult()
    for (season, round_number), group in group_by_round(rows, min_season).items():
        result += upsert_by_id(db, Season, season, {}, key_name="year")
        entries = build_entries(group, db)
        result += replace_standings(db, model, season, round_number, key_name, entries)
    return result


def upsert_driver_standings(
    db: Session, rows: Sequence[JolpicaDriverStanding], min_season: int
) -> IngestResult:
    return upsert_standings(db, rows, min_season, DriverStanding, "driver_id", driver_entries)


def upsert_constructor_standings(
    db: Session, rows: Sequence[JolpicaConstructorStanding], min_season: int
) -> IngestResult:
    return upsert_standings(
        db, rows, min_season, ConstructorStanding, "constructor_id", constructor_entries
    )
