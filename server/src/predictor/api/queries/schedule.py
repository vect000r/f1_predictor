import datetime as dt
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from predictor.api.schemas.common import CircuitRef, SessionRef
from predictor.api.schemas.schedule import RaceSummary
from predictor.db.models import Circuit, Race, RaceSession
from predictor.domain import SessionKind
from predictor.season import race_status

SESSION_KIND_ORDER = {kind: position for position, kind in enumerate(SessionKind)}


def session_sort_key(session: RaceSession) -> tuple[bool, float, int]:
    timestamp = session.starts_at.timestamp() if session.starts_at else 0.0
    return (session.starts_at is None, timestamp, SESSION_KIND_ORDER[session.kind])


def session_refs(race: Race) -> list[SessionRef]:
    return [
        SessionRef(
            kind=session.kind, starts_at=session.starts_at, has_results=bool(session.results)
        )
        for session in sorted(race.sessions, key=session_sort_key)
    ]


def race_summary(race: Race, circuit: Circuit, now: dt.datetime) -> RaceSummary:
    return RaceSummary(
        round=race.round,
        name=race.name,
        date=race.date,
        circuit=CircuitRef.model_validate(circuit),
        has_sprint=any(session.kind is SessionKind.SPRINT for session in race.sessions),
        status=race_status(race, now),
        sessions=session_refs(race),
    )


def load_races(db: Session, season: int) -> Sequence[Race]:
    return db.scalars(
        select(Race)
        .where(Race.season == season)
        .order_by(Race.round)
        .options(selectinload(Race.sessions).selectinload(RaceSession.results))
    ).all()


def season_schedule(db: Session, season: int, now: dt.datetime) -> list[RaceSummary]:
    races = load_races(db, season)
    circuit_ids = {race.circuit_id for race in races}
    circuits = {
        circuit.id: circuit
        for circuit in db.scalars(select(Circuit).where(Circuit.id.in_(circuit_ids)))
    }
    return [race_summary(race, circuits[race.circuit_id], now) for race in races]
