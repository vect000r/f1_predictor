from sqlalchemy import func, select
from sqlalchemy.orm import Session

from predictor.api.schemas.common import ConstructorRef, DriverRef
from predictor.api.schemas.standings import ConstructorStandingRow, DriverStandingRow
from predictor.db.models import Constructor, ConstructorStanding, Driver, DriverStanding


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
