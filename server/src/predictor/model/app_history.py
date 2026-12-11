from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from predictor.db.models import Race, RaceSession, SessionResult
from predictor.domain import RESULT_SESSION_KINDS, SessionKind
from predictor.model import records
from predictor.model.records import Entry, History, RaceInfo, RaceKey

DISQUALIFIED = "disqualified"
DID_NOT_START = "did not start"
FINISHED_STATUS = "finished"
LAPPED_STATUS = "lapped"
POSITION_TEXT_CLASSES = {"D": records.DSQ, "E": records.DSQ, "W": records.DNS, "F": records.DNQ}


def classify_result(position_text: str, status: str | None) -> str:
    text = (status or "").lower()
    if text == DISQUALIFIED:
        return records.DSQ
    if text == DID_NOT_START:
        return records.DNS
    if position_text in POSITION_TEXT_CLASSES:
        return POSITION_TEXT_CLASSES[position_text]
    if position_text.isdigit():
        if text == FINISHED_STATUS:
            return records.FINISHED
        if text == LAPPED_STATUS or text.startswith("+"):
            return records.LAPPED
    return records.DNF


def lap_time_ms(text: str | None) -> int | None:
    if not text:
        return None
    seconds = 0.0
    try:
        for part in text.split(":"):
            seconds = seconds * 60 + float(part)
    except ValueError:
        return None
    return round(seconds * 1000) if seconds > 0 else None


def app_entry(season: int, round_number: int, kind: SessionKind, row: SessionResult) -> Entry:
    if kind is SessionKind.QUALIFYING:
        times = [lap_time_ms(text) for text in (row.q1, row.q2, row.q3)]
        return Entry(
            season,
            round_number,
            records.QUALIFYING,
            row.driver_id,
            row.constructor_id,
            position=row.position,
            q_best_ms=min((time for time in times if time is not None), default=None),
        )
    return Entry(
        season,
        round_number,
        kind.value,
        row.driver_id,
        row.constructor_id,
        grid=row.grid,
        position=row.position,
        status_class=classify_result(row.position_text, row.status),
        laps=row.laps,
        points=row.points,
    )


def race_info(race: Race) -> RaceInfo:
    has_sprint = any(session.kind is SessionKind.SPRINT for session in race.sessions)
    return RaceInfo(race.season, race.round, race.date, race.circuit_id, has_sprint)


def merge_with_app_history(db: Session, bundle: History, cutoff: RaceKey) -> History:
    season, round_number = cutoff
    after_cutoff = or_(Race.season > season, and_(Race.season == season, Race.round > round_number))
    app_races = db.scalars(select(Race).where(after_cutoff)).all()
    cancelled = {(race.season, race.round) for race in app_races if race.cancelled}
    races = {race.key: race for race in bundle.races}
    races |= {(race.season, race.round): race_info(race) for race in app_races}
    rows = db.execute(
        select(Race.season, Race.round, RaceSession.kind, SessionResult)
        .join(RaceSession, RaceSession.race_id == Race.id)
        .join(SessionResult, SessionResult.session_id == RaceSession.id)
        .where(
            after_cutoff,
            Race.cancelled.is_(False),
            RaceSession.kind.in_(RESULT_SESSION_KINDS),
        )
    )
    app_entries = [app_entry(*row) for row in rows]
    replaced = {(entry.key, entry.session) for entry in app_entries}
    kept = [
        entry
        for entry in bundle.entries
        if entry.key not in cancelled and (entry.key, entry.session) not in replaced
    ]
    return History.of(
        (race for key, race in races.items() if key not in cancelled), [*kept, *app_entries]
    )
