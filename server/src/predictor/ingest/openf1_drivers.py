from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import Session

from predictor.db.models import Driver, Race, RaceSession, SessionResult
from predictor.domain import SessionKind
from predictor.sources.openf1 import OpenF1Driver

LATEST_RESULT_RANK = 1
SESSION_PRIORITY = {SessionKind.RACE: 0, SessionKind.SPRINT: 1}
LOWEST_SESSION_PRIORITY = 2


@dataclass(frozen=True)
class DriverKey:
    driver_id: str
    constructor_id: str


def latest_results(season: int, partition_by: ColumnElement, *conditions: ColumnElement):
    session_priority = case(SESSION_PRIORITY, value=RaceSession.kind, else_=LOWEST_SESSION_PRIORITY)
    rank = func.row_number().over(
        partition_by=partition_by,
        order_by=(Race.round.desc(), session_priority, SessionResult.id.desc()),
    )
    return (
        select(
            SessionResult.car_number.label("car_number"),
            SessionResult.driver_id.label("driver_id"),
            SessionResult.constructor_id.label("constructor_id"),
            rank.label("result_rank"),
        )
        .join(RaceSession, RaceSession.id == SessionResult.session_id)
        .join(Race, Race.id == RaceSession.race_id)
        .where(Race.season == season, *conditions)
        .subquery()
    )


def keys_by_car_number(db: Session, season: int, numbers: Iterable[int]) -> dict[int, DriverKey]:
    latest = latest_results(
        season, SessionResult.car_number, SessionResult.car_number.in_(list(numbers))
    )
    stmt = select(latest.c.car_number, latest.c.driver_id, latest.c.constructor_id).where(
        latest.c.result_rank == LATEST_RESULT_RANK
    )
    return {number: DriverKey(driver, team) for number, driver, team in db.execute(stmt)}


def keys_by_code(db: Session, season: int, codes: Iterable[str]) -> dict[str, list[DriverKey]]:
    latest = latest_results(season, SessionResult.driver_id)
    stmt = (
        select(func.upper(Driver.code), latest.c.driver_id, latest.c.constructor_id)
        .join(Driver, Driver.id == latest.c.driver_id)
        .where(
            latest.c.result_rank == LATEST_RESULT_RANK,
            func.upper(Driver.code).in_([code.upper() for code in codes]),
        )
    )
    keys: defaultdict[str, list[DriverKey]] = defaultdict(list)
    for code, driver, team in db.execute(stmt):
        keys[code].append(DriverKey(driver, team))
    return keys


def build_driver_map(
    db: Session, season: int, drivers: Sequence[OpenF1Driver]
) -> dict[int, DriverKey]:
    by_number = keys_by_car_number(db, season, {driver.driver_number for driver in drivers})
    codes = {
        driver.name_acronym
        for driver in drivers
        if driver.name_acronym and driver.driver_number not in by_number
    }
    by_code = keys_by_code(db, season, codes) if codes else {}
    driver_map: dict[int, DriverKey] = {}
    for driver in drivers:
        key = by_number.get(driver.driver_number)
        if key is None and driver.name_acronym:
            candidates = by_code.get(driver.name_acronym.upper(), [])
            key = candidates[0] if len(candidates) == 1 else None
        if key is not None:
            driver_map[driver.driver_number] = key
    return driver_map
