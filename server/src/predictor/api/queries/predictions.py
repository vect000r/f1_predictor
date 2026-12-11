from collections.abc import Collection

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, selectinload

from predictor.api.schemas.common import ConstructorRef, DriverRef
from predictor.db.models import (
    Constructor,
    ConstructorStanding,
    Driver,
    Race,
    RaceSession,
    SessionResult,
)
from predictor.domain import SessionKind
from predictor.model.history_db import DriverName, Names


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


def session_positions(db: Session, race: Race, kind: SessionKind) -> dict[str, int | None]:
    rows = db.execute(
        select(SessionResult.driver_id, SessionResult.position)
        .join(RaceSession, RaceSession.id == SessionResult.session_id)
        .where(RaceSession.race_id == race.id, RaceSession.kind == kind)
    )
    return {driver_id: position for driver_id, position in rows}


def races_after(db: Session, season: int, after_round: int) -> list[Race]:
    return list(
        db.scalars(
            select(Race)
            .options(selectinload(Race.sessions))
            .where(Race.season == season, Race.round > after_round, Race.cancelled.is_(False))
            .order_by(Race.round)
        )
    )


def constructor_points_after(db: Session, season: int, after_round: int) -> dict[str, float]:
    rows = db.execute(
        select(ConstructorStanding.constructor_id, ConstructorStanding.points).where(
            ConstructorStanding.season == season, ConstructorStanding.round == after_round
        )
    )
    return {constructor_id: points for constructor_id, points in rows}


def driver_refs(db: Session, driver_ids: Collection[str], names: Names) -> dict[str, DriverRef]:
    stored = drivers_by_id(db, driver_ids)
    refs = {}
    for driver_id in driver_ids:
        if driver_id in stored:
            refs[driver_id] = DriverRef.model_validate(stored[driver_id])
            continue
        name = names.drivers.get(driver_id) or DriverName(None, "", driver_id)
        refs[driver_id] = DriverRef(
            id=driver_id,
            code=name.code,
            given_name=name.given_name,
            family_name=name.family_name,
        )
    return refs


def constructor_refs(
    db: Session, constructor_ids: Collection[str], names: Names
) -> dict[str, ConstructorRef]:
    rows = db.scalars(select(Constructor).where(Constructor.id.in_(constructor_ids)))
    stored = {row.id: row.name for row in rows}
    return {
        constructor_id: ConstructorRef(
            id=constructor_id,
            name=stored.get(constructor_id)
            or names.constructors.get(constructor_id, constructor_id),
        )
        for constructor_id in constructor_ids
    }
