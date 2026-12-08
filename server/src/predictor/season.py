import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from predictor.db.models import Race, RaceSession, Season, SessionResult, SyncRun
from predictor.domain import SessionKind

RaceStatus = Literal["upcoming", "in_progress", "completed", "cancelled"]
Phase = Literal["pre_season", "in_season", "off_season"]


@dataclass(frozen=True)
class NextEvent:
    season: int
    round: int
    race_name: str
    session: SessionKind
    starts_at: dt.datetime


@dataclass(frozen=True)
class StatusInfo:
    phase: Phase
    season: int | None
    standings_season: int | None
    latest_completed_round: int | None
    next_event: NextEvent | None


def has_race_result(race: Race) -> bool:
    return any(session.kind is SessionKind.RACE and session.results for session in race.sessions)


def earliest_session_start(race: Race) -> dt.datetime | None:
    return min((s.starts_at for s in race.sessions if s.starts_at is not None), default=None)


def race_status(race: Race, now: dt.datetime) -> RaceStatus:
    if race.cancelled:
        return "cancelled"
    if has_race_result(race):
        return "completed"
    weekend_start = earliest_session_start(race)
    if weekend_start is not None and now >= weekend_start:
        return "in_progress"
    return "upcoming"


def completed_races_stmt(min_season: int) -> Select[tuple[int, int]]:
    return (
        select(Race.season, Race.round)
        .join(RaceSession, RaceSession.race_id == Race.id)
        .join(SessionResult, SessionResult.session_id == RaceSession.id)
        .where(
            Race.cancelled.is_(False),
            RaceSession.kind == SessionKind.RACE,
            Race.season >= min_season,
        )
        .distinct()
    )


def completed_rounds_by_season(db: Session, min_season: int) -> dict[int, set[int]]:
    rounds: defaultdict[int, set[int]] = defaultdict(set)
    for season, round_number in db.execute(completed_races_stmt(min_season)):
        rounds[season].add(round_number)
    return dict(rounds)


def active_race_counts(db: Session, min_season: int) -> dict[int, int]:
    stmt = (
        select(Race.season, func.count())
        .where(Race.cancelled.is_(False), Race.season >= min_season)
        .group_by(Race.season)
    )
    return {season: count for season, count in db.execute(stmt)}


def find_next_event(db: Session, now: dt.datetime, min_season: int) -> NextEvent | None:
    stmt = (
        select(Race.season, Race.round, Race.name, RaceSession.kind, RaceSession.starts_at)
        .join(Race, Race.id == RaceSession.race_id)
        .where(
            Race.cancelled.is_(False),
            Race.season >= min_season,
            RaceSession.starts_at > now,
        )
        .order_by(RaceSession.starts_at, Race.season, Race.round, RaceSession.id)
        .limit(1)
    )
    row = db.execute(stmt).first()
    return NextEvent(*row) if row else None


def next_race(db: Session, season: int) -> Race | None:
    completed_race_ids = (
        select(RaceSession.race_id)
        .join(SessionResult, SessionResult.session_id == RaceSession.id)
        .where(RaceSession.kind == SessionKind.RACE)
    )
    stmt = (
        select(Race)
        .where(Race.season == season, Race.cancelled.is_(False), Race.id.not_in(completed_race_ids))
        .order_by(Race.round)
        .limit(1)
    )
    return db.scalars(stmt).first()


def latest_completed_race(db: Session, min_season: int, season: int | None = None) -> Race | None:
    stmt = (
        select(Race)
        .join(RaceSession, RaceSession.race_id == Race.id)
        .join(SessionResult, SessionResult.session_id == RaceSession.id)
        .where(
            Race.cancelled.is_(False),
            RaceSession.kind == SessionKind.RACE,
            Race.season >= min_season,
        )
        .order_by(Race.season.desc(), Race.round.desc())
        .limit(1)
    )
    if season is not None:
        stmt = stmt.where(Race.season == season)
    return db.scalars(stmt).first()


def season_phase(completed_count: int, active_count: int) -> Phase:
    if completed_count == 0:
        return "pre_season"
    return "in_season" if completed_count < active_count else "off_season"


def resolve_status(db: Session, now: dt.datetime, min_season: int) -> StatusInfo:
    next_event = find_next_event(db, now, min_season)
    race_counts = active_race_counts(db, min_season)
    if not race_counts:
        return StatusInfo("pre_season", None, None, None, next_event)
    display_season = max(race_counts)
    completed = completed_rounds_by_season(db, min_season)
    completed_in_display = completed.get(display_season, set())
    earlier_completed = (season for season in completed if season < display_season)
    return StatusInfo(
        phase=season_phase(len(completed_in_display), race_counts[display_season]),
        season=display_season,
        standings_season=display_season
        if completed_in_display
        else max(earlier_completed, default=None),
        latest_completed_round=max(completed_in_display, default=None),
        next_event=next_event,
    )


@dataclass(frozen=True)
class SeasonSummary:
    year: int
    rounds: int
    completed_rounds: int


def latest_sync(db: Session) -> SyncRun | None:
    stmt = (
        select(SyncRun)
        .where(SyncRun.finished_at.is_not(None))
        .order_by(SyncRun.finished_at.desc(), SyncRun.id.desc())
        .limit(1)
    )
    return db.scalars(stmt).first()


def season_summaries(db: Session, min_season: int) -> list[SeasonSummary]:
    years = db.scalars(
        select(Season.year).where(Season.year >= min_season).order_by(Season.year.desc())
    ).all()
    rounds = active_race_counts(db, min_season)
    completed = completed_rounds_by_season(db, min_season)
    return [
        SeasonSummary(year, rounds.get(year, 0), len(completed.get(year, ()))) for year in years
    ]
