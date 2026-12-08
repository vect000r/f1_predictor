from dataclasses import dataclass, field

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from predictor.api.schemas.common import ConstructorRef, DriverRef
from predictor.api.schemas.drivers import (
    DriverDetail,
    DriverListEntry,
    DriverRound,
    DriverSeasonStanding,
    DriverStandingSummary,
)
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


WEEKEND_ORDER = {
    SessionKind.QUALIFYING: 0,
    SessionKind.SPRINT_QUALIFYING: 1,
    SessionKind.SPRINT: 2,
    SessionKind.RACE: 3,
}


@dataclass
class RoundSessions:
    name: str
    by_kind: dict[SessionKind, SessionResult] = field(default_factory=dict)


def driver_season_rows(db: Session, season: int, driver_id: str):
    weekend_order = case(WEEKEND_ORDER, value=RaceSession.kind)
    stmt = (
        select(SessionResult, RaceSession.kind, Race.round, Race.name, Driver, Constructor)
        .join(RaceSession, RaceSession.id == SessionResult.session_id)
        .join(Race, Race.id == RaceSession.race_id)
        .join(Driver, Driver.id == SessionResult.driver_id)
        .join(Constructor, Constructor.id == SessionResult.constructor_id)
        .where(Race.season == season, SessionResult.driver_id == driver_id)
        .order_by(Race.round, weekend_order, SessionResult.id)
    )
    return db.execute(stmt).all()


def driver_season_standing(db: Session, season: int, driver_id: str) -> DriverSeasonStanding | None:
    latest_round = (
        select(func.max(DriverStanding.round)).where(DriverStanding.season == season)
    ).scalar_subquery()
    standing = db.scalars(
        select(DriverStanding).where(
            DriverStanding.season == season,
            DriverStanding.driver_id == driver_id,
            DriverStanding.round == latest_round,
        )
    ).one_or_none()
    if standing is None:
        return None
    return DriverSeasonStanding(
        position=standing.position, points=standing.points, wins=standing.wins
    )


def round_entry(round_number: int, sessions: RoundSessions) -> DriverRound:
    race = sessions.by_kind.get(SessionKind.RACE)
    qualifying = sessions.by_kind.get(SessionKind.QUALIFYING)
    sprint = sessions.by_kind.get(SessionKind.SPRINT)
    return DriverRound(
        round=round_number,
        race_name=sessions.name,
        qualifying_position=qualifying.position if qualifying else None,
        grid=race.grid if race else None,
        position=race.position if race else None,
        position_text=race.position_text if race else None,
        points=race.points if race else 0,
        sprint_points=sprint.points if sprint else None,
    )


def driver_detail(db: Session, season: int, driver_id: str) -> DriverDetail | None:
    rows = driver_season_rows(db, season, driver_id)
    if not rows:
        return None
    rounds: dict[int, RoundSessions] = {}
    constructors: dict[str, Constructor] = {}
    for result, kind, round_number, race_name, _, constructor in rows:
        rounds.setdefault(round_number, RoundSessions(race_name)).by_kind[kind] = result
        constructors.setdefault(constructor.id, constructor)
    driver = rows[0][4]
    return DriverDetail(
        season=season,
        driver=DriverRef.model_validate(driver),
        nationality=driver.nationality,
        permanent_number=driver.permanent_number,
        constructors=[ConstructorRef.model_validate(entry) for entry in constructors.values()],
        standing=driver_season_standing(db, season, driver_id),
        results=[round_entry(number, sessions) for number, sessions in rounds.items()],
    )
