from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from predictor.api.schemas.common import ConstructorRef, DriverRef
from predictor.api.schemas.drivers import DriverListEntry, DriverStandingSummary
from predictor.db.models import (
    Constructor,
    Driver,
    DriverStanding,
    Race,
    RaceSession,
    SessionResult,
)
from predictor.domain import SessionKind

LATEST_RESULT_RANK = 1
SESSION_PRIORITY = {SessionKind.RACE: 0, SessionKind.SPRINT: 1}
LOWEST_SESSION_PRIORITY = 2


def latest_result_per_driver(season: int):
    session_priority = case(SESSION_PRIORITY, value=RaceSession.kind, else_=LOWEST_SESSION_PRIORITY)
    rank = func.row_number().over(
        partition_by=SessionResult.driver_id,
        order_by=(Race.round.desc(), session_priority, SessionResult.id.desc()),
    )
    return (
        select(
            SessionResult.driver_id.label("driver_id"),
            SessionResult.constructor_id.label("constructor_id"),
            rank.label("result_rank"),
        )
        .join(RaceSession, RaceSession.id == SessionResult.session_id)
        .join(Race, Race.id == RaceSession.race_id)
        .where(Race.season == season)
        .subquery()
    )


def season_driver_entries(db: Session, season: int) -> list[DriverListEntry]:
    latest = latest_result_per_driver(season)
    latest_standings_round = (
        select(func.max(DriverStanding.round)).where(DriverStanding.season == season)
    ).scalar_subquery()
    stmt = (
        select(Driver, Constructor, DriverStanding)
        .join(latest, latest.c.driver_id == Driver.id)
        .outerjoin(Constructor, Constructor.id == latest.c.constructor_id)
        .outerjoin(
            DriverStanding,
            and_(
                DriverStanding.driver_id == Driver.id,
                DriverStanding.season == season,
                DriverStanding.round == latest_standings_round,
            ),
        )
        .where(latest.c.result_rank == LATEST_RESULT_RANK)
        .order_by(
            DriverStanding.position.is_(None),
            DriverStanding.position,
            Driver.family_name,
            Driver.id,
        )
    )
    return [
        DriverListEntry(
            driver=DriverRef.model_validate(driver),
            nationality=driver.nationality,
            permanent_number=driver.permanent_number,
            constructor=ConstructorRef.model_validate(constructor) if constructor else None,
            standing=(
                DriverStandingSummary(position=standing.position, points=standing.points)
                if standing
                else None
            ),
        )
        for driver, constructor, standing in db.execute(stmt)
    ]
