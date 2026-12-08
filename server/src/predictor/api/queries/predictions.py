from collections.abc import Collection

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from predictor.db.models import Constructor, Driver, Race, RaceSession, SessionResult
from predictor.domain import SessionKind


def find_race(db: Session, season: int, round_number: int) -> Race | None:
    return db.scalars(
        select(Race).where(
            Race.season == season, Race.round == round_number, Race.cancelled.is_(False)
        )
    ).one_or_none()


def drivers_by_id(db: Session, driver_ids: Collection[str]) -> dict[str, Driver]:
    rows = db.scalars(select(Driver).where(Driver.id.in_(driver_ids)))
    return {driver.id: driver for driver in rows}


def constructors_by_driver(
    db: Session, driver_ids: Collection[str], race: Race
) -> dict[str, Constructor]:
    not_after_race = or_(
        Race.season < race.season,
        and_(Race.season == race.season, Race.round <= race.round),
    )
    rows = db.execute(
        select(SessionResult.driver_id, Constructor)
        .join(Constructor, Constructor.id == SessionResult.constructor_id)
        .join(RaceSession, RaceSession.id == SessionResult.session_id)
        .join(Race, Race.id == RaceSession.race_id)
        .where(
            SessionResult.driver_id.in_(driver_ids),
            RaceSession.kind.in_((SessionKind.QUALIFYING, SessionKind.RACE)),
            not_after_race,
        )
        .order_by(Race.season, Race.round, RaceSession.id)
    )
    return {driver_id: constructor for driver_id, constructor in rows}
