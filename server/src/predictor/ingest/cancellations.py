from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from predictor.db.models import Race, RaceSession, SessionResult
from predictor.domain import SessionKind
from predictor.ingest.common import IngestResult
from predictor.ingest.openf1_races import (
    canonical_country,
    match_by_country,
    match_race,
    season_races,
)
from predictor.sources.openf1 import OpenF1Meeting, OpenF1Session


def has_race_results(db: Session, race: Race) -> bool:
    return (
        db.scalars(
            select(SessionResult.id)
            .join(RaceSession, RaceSession.id == SessionResult.session_id)
            .where(RaceSession.race_id == race.id, RaceSession.kind == SessionKind.RACE)
            .limit(1)
        ).first()
        is not None
    )


def matched_race(
    db: Session, season: int, meeting: OpenF1Meeting, sessions: Sequence[OpenF1Session]
) -> Race | None:
    if any(session.meeting_key == meeting.meeting_key for session in sessions):
        return match_race(db, season, meeting.meeting_key, sessions)
    if not meeting.country_name:
        return None
    return match_by_country(
        season_races(db, season), {canonical_country(meeting.country_name)}, [meeting.date_start]
    )


def apply_cancellations(
    db: Session,
    season: int,
    meetings: Sequence[OpenF1Meeting],
    sessions: Sequence[OpenF1Session],
) -> IngestResult:
    changed = 0
    for meeting in meetings:
        if not meeting.is_cancelled:
            continue
        race = matched_race(db, season, meeting, sessions)
        if race is None or race.cancelled or has_race_results(db, race):
            continue
        race.cancelled = True
        changed += 1
    db.flush()
    return IngestResult(changed)
