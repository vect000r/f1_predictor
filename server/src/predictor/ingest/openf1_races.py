from collections.abc import Sequence
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from predictor.db.models import Circuit, Race
from predictor.domain import SessionKind
from predictor.sources.openf1 import OpenF1Session

DATE_TOLERANCE = timedelta(days=1)
COUNTRY_TOLERANCE = timedelta(days=3)
COUNTRY_ALIASES = {
    "usa": "united states",
    "uk": "united kingdom",
    "uae": "united arab emirates",
}


def canonical_country(name: str) -> str:
    key = name.casefold().strip()
    return COUNTRY_ALIASES.get(key, key)


def find_openf1_session(
    sessions: Sequence[OpenF1Session], meeting_key: int, kind: SessionKind
) -> OpenF1Session | None:
    for session in sessions:
        if session.meeting_key == meeting_key and session.kind is kind:
            return session
    return None


def race_moment(race: Race) -> datetime:
    return race.starts_at or datetime.combine(race.date, time.min, tzinfo=UTC)


def closest_race(
    races: Sequence[Race],
    session_starts: Sequence[datetime],
    tolerance: timedelta,
) -> Race | None:
    best: tuple[timedelta, Race] | None = None
    for race in races:
        moment = race_moment(race)
        distance = min(abs(moment - start) for start in session_starts)
        if distance <= tolerance and (best is None or distance < best[0]):
            best = (distance, race)
    return best[1] if best else None


def season_races(db: Session, season: int) -> list[tuple[Race, str | None]]:
    rows = db.execute(
        select(Race, Circuit.country)
        .join(Circuit, Race.circuit_id == Circuit.id)
        .where(Race.season == season)
    ).all()
    return [(race, country) for race, country in rows]


def match_by_country(
    rows: Sequence[tuple[Race, str | None]],
    countries: set[str],
    session_starts: Sequence[datetime],
) -> Race | None:
    same_country = [
        race for race, country in rows if country and canonical_country(country) in countries
    ]
    return closest_race(same_country, session_starts, COUNTRY_TOLERANCE)


def match_race(
    db: Session, season: int, meeting_key: int, sessions: Sequence[OpenF1Session]
) -> Race | None:
    meeting_sessions = [session for session in sessions if session.meeting_key == meeting_key]
    if not meeting_sessions:
        return None
    rows = season_races(db, season)
    race_session = find_openf1_session(meeting_sessions, meeting_key, SessionKind.RACE)
    if race_session is not None:
        by_date = closest_race(
            [race for race, _ in rows], [race_session.date_start], DATE_TOLERANCE
        )
        if by_date is not None:
            return by_date
    countries = {
        canonical_country(session.country_name)
        for session in meeting_sessions
        if session.country_name
    }
    starts = [session.date_start for session in meeting_sessions]
    return match_by_country(rows, countries, starts)
