from collections.abc import Sequence

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from predictor.db.models import Circuit, Race, RaceSession, Season, SessionResult
from predictor.domain import SessionKind
from predictor.ingest.common import IngestResult, upsert_by_id, upsert_by_unique
from predictor.sources.jolpica import JolpicaRace


def has_race_results(db: Session, race: Race) -> bool:
    race_results = (
        select(SessionResult.id)
        .join(RaceSession, SessionResult.session_id == RaceSession.id)
        .where(RaceSession.race_id == race.id, RaceSession.kind == SessionKind.RACE)
    )
    return db.scalar(select(exists(race_results))) is True


def upsert_circuit(db: Session, race: JolpicaRace) -> IngestResult:
    circuit = race.circuit
    values = {
        "name": circuit.name,
        "locality": circuit.locality,
        "country": circuit.country,
    }
    return upsert_by_id(db, Circuit, circuit.id, values)


def remove_unlisted_sessions(db: Session, race_row: Race, listed: set[SessionKind]) -> int:
    removed = 0
    stored = db.scalars(select(RaceSession).where(RaceSession.race_id == race_row.id)).all()
    for session in stored:
        if session.kind not in listed and not session.results:
            db.delete(session)
            removed += 1
    db.flush()
    return removed


def upsert_sessions(db: Session, race: JolpicaRace, race_row: Race) -> int:
    changed = 0
    for session in race.sessions:
        keys = {"race_id": race_row.id, "kind": session.kind}
        _, session_changed = upsert_by_unique(
            db, RaceSession, keys, {"starts_at": session.starts_at}
        )
        changed += int(session_changed)
    listed = {session.kind for session in race.sessions}
    return changed + remove_unlisted_sessions(db, race_row, listed)


def upsert_race(db: Session, race: JolpicaRace) -> IngestResult:
    result = upsert_by_id(db, Season, race.season, {}, key_name="year")
    result += upsert_circuit(db, race)
    values = {
        "name": race.name,
        "circuit_id": race.circuit.id,
        "date": race.date,
        "starts_at": race.starts_at,
        "cancelled": False,
    }
    race_row, race_changed = upsert_by_unique(
        db, Race, {"season": race.season, "round": race.round}, values
    )
    result += IngestResult(int(race_changed))
    return result + IngestResult(upsert_sessions(db, race, race_row))


def cancel_missing_rounds(db: Session, season: int, listed_rounds: set[int]) -> IngestResult:
    cancelled = 0
    for race_row in db.scalars(select(Race).where(Race.season == season)).all():
        if race_row.round in listed_rounds or race_row.cancelled:
            continue
        if not has_race_results(db, race_row):
            race_row.cancelled = True
            cancelled += 1
    db.flush()
    return IngestResult(cancelled)


def upsert_schedule(db: Session, races: Sequence[JolpicaRace], min_season: int) -> IngestResult:
    eligible = [race for race in races if race.season >= min_season]
    result = IngestResult()
    listed_rounds: dict[int, set[int]] = {}
    for race in eligible:
        result += upsert_race(db, race)
        listed_rounds.setdefault(race.season, set()).add(race.round)
    for season, rounds in listed_rounds.items():
        result += cancel_missing_rounds(db, season, rounds)
    return result
