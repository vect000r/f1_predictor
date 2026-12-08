from collections import defaultdict

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from predictor.api.schemas.common import ConstructorRef, DriverRef
from predictor.api.schemas.standings import (
    ConstructorStandingRow,
    DriverHistory,
    DriverStandingRow,
    HistoryRound,
)
from predictor.db.models import Constructor, ConstructorStanding, Driver, DriverStanding, Race


def latest_driver_standings_round(db: Session, season: int) -> int | None:
    return db.scalar(select(func.max(DriverStanding.round)).where(DriverStanding.season == season))


def driver_standing_rows(db: Session, season: int, round_number: int) -> list[DriverStandingRow]:
    stmt = (
        select(DriverStanding, Driver, Constructor)
        .join(Driver, Driver.id == DriverStanding.driver_id)
        .outerjoin(Constructor, Constructor.id == DriverStanding.constructor_id)
        .where(DriverStanding.season == season, DriverStanding.round == round_number)
        .order_by(
            DriverStanding.position.is_(None),
            DriverStanding.position,
            DriverStanding.points.desc(),
            DriverStanding.driver_id,
        )
    )
    return [
        DriverStandingRow(
            position=standing.position,
            driver=DriverRef.model_validate(driver),
            constructor=ConstructorRef.model_validate(constructor) if constructor else None,
            points=standing.points,
            wins=standing.wins,
        )
        for standing, driver, constructor in db.execute(stmt)
    ]


def latest_constructor_standings_round(db: Session, season: int) -> int | None:
    return db.scalar(
        select(func.max(ConstructorStanding.round)).where(ConstructorStanding.season == season)
    )


def constructor_standing_rows(
    db: Session, season: int, round_number: int
) -> list[ConstructorStandingRow]:
    stmt = (
        select(ConstructorStanding, Constructor)
        .join(Constructor, Constructor.id == ConstructorStanding.constructor_id)
        .where(ConstructorStanding.season == season, ConstructorStanding.round == round_number)
        .order_by(
            ConstructorStanding.position.is_(None),
            ConstructorStanding.position,
            ConstructorStanding.points.desc(),
            ConstructorStanding.constructor_id,
        )
    )
    return [
        ConstructorStandingRow(
            position=standing.position,
            constructor=ConstructorRef.model_validate(constructor),
            points=standing.points,
            wins=standing.wins,
        )
        for standing, constructor in db.execute(stmt)
    ]


def history_rounds(db: Session, season: int) -> list[HistoryRound]:
    stmt = (
        select(DriverStanding.round, Race.name)
        .outerjoin(
            Race, and_(Race.season == DriverStanding.season, Race.round == DriverStanding.round)
        )
        .where(DriverStanding.season == season)
        .group_by(DriverStanding.round, Race.name)
        .order_by(DriverStanding.round)
    )
    return [
        HistoryRound(round=round_number, race_name=name) for round_number, name in db.execute(stmt)
    ]


def latest_position_order(driver_id: str, latest: dict[str, int | None], present: bool):
    position = latest.get(driver_id)
    return (not present, position is None, position or 0, driver_id)


def driver_history(db: Session, season: int, rounds: list[HistoryRound]) -> list[DriverHistory]:
    if not rounds:
        return []
    stmt = (
        select(DriverStanding, Driver)
        .join(Driver, Driver.id == DriverStanding.driver_id)
        .where(DriverStanding.season == season)
    )
    points: dict[str, dict[int, float]] = defaultdict(dict)
    drivers: dict[str, Driver] = {}
    latest: dict[str, int | None] = {}
    latest_round = rounds[-1].round
    for standing, driver in db.execute(stmt):
        points[driver.id][standing.round] = standing.points
        drivers[driver.id] = driver
        if standing.round == latest_round:
            latest[driver.id] = standing.position
    ordered = sorted(
        drivers, key=lambda driver_id: latest_position_order(driver_id, latest, driver_id in latest)
    )
    return [
        DriverHistory(
            driver=DriverRef.model_validate(drivers[driver_id]),
            points=[points[driver_id].get(entry.round) for entry in rounds],
        )
        for driver_id in ordered
    ]
