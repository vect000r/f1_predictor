from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from predictor.db.models import DriverStanding, Race, RaceSession, SessionResult
from predictor.domain import SessionKind
from predictor.predictions.championship import DriverPoints, RoundInfo, SeasonData
from predictor.predictions.race import RaceRecord

RoundKey = tuple[int, int]
Standings = dict[RoundKey, dict[str, int]]


def load_race_history(db: Session, min_season: int) -> list[RaceRecord]:
    race_filter = and_(Race.cancelled.is_(False), Race.season >= min_season)
    races = db.execute(
        select(Race.id, Race.season, Race.round)
        .where(race_filter)
        .order_by(Race.season, Race.round)
    ).all()
    result_rows = db.execute(
        select(
            RaceSession.race_id, RaceSession.kind, SessionResult.driver_id, SessionResult.position
        )
        .join(SessionResult, SessionResult.session_id == RaceSession.id)
        .join(Race, Race.id == RaceSession.race_id)
        .where(race_filter, RaceSession.kind.in_((SessionKind.RACE, SessionKind.QUALIFYING)))
    ).all()
    finishing: dict[int, dict[str, int | None]] = defaultdict(dict)
    qualifying: dict[int, dict[str, int]] = defaultdict(dict)
    for race_id, kind, driver_id, position in result_rows:
        if kind is SessionKind.RACE:
            finishing[race_id][driver_id] = position
        elif position is not None:
            qualifying[race_id][driver_id] = position
    return [
        RaceRecord(season, round_number, finishing[race_id], qualifying[race_id])
        for race_id, season, round_number in races
    ]


def group_standings(rows: Iterable[tuple[int, int, str, int | None]]) -> Standings:
    standings: Standings = defaultdict(dict)
    for season, round_number, driver_id, position in rows:
        if position is not None:
            standings[(season, round_number)][driver_id] = position
    return standings


def positions_before(
    standings: Mapping[RoundKey, Mapping[str, int]], race: RoundKey
) -> dict[str, int]:
    earlier = [key for key in standings if key < race]
    return dict(standings[max(earlier)]) if earlier else {}


def load_prior_positions(db: Session, season: int, round_number: int) -> dict[str, int]:
    before_race = or_(
        DriverStanding.season < season,
        and_(DriverStanding.season == season, DriverStanding.round < round_number),
    )
    rows = db.execute(
        select(
            DriverStanding.season,
            DriverStanding.round,
            DriverStanding.driver_id,
            DriverStanding.position,
        ).where(before_race)
    ).all()
    return positions_before(group_standings(rows), (season, round_number))


def load_prior_positions_by_race(
    db: Session, history: Sequence[RaceRecord]
) -> dict[RoundKey, dict[str, int]]:
    if not history:
        return {}
    rows = db.execute(
        select(
            DriverStanding.season,
            DriverStanding.round,
            DriverStanding.driver_id,
            DriverStanding.position,
        ).where(DriverStanding.season <= max(race.season for race in history))
    ).all()
    standings = group_standings(rows)
    return {
        (race.season, race.round): positions_before(standings, (race.season, race.round))
        for race in history
    }


def points_tables(
    db: Session, min_season: int
) -> tuple[dict[RoundKey, set[SessionKind]], dict[SessionKind, dict[RoundKey, dict[str, float]]]]:
    rows = db.execute(
        select(
            Race.season, Race.round, RaceSession.kind, SessionResult.driver_id, SessionResult.points
        )
        .join(RaceSession, RaceSession.race_id == Race.id)
        .join(SessionResult, SessionResult.session_id == RaceSession.id)
        .where(
            Race.season >= min_season, RaceSession.kind.in_((SessionKind.RACE, SessionKind.SPRINT))
        )
    ).all()
    played: dict[RoundKey, set[SessionKind]] = defaultdict(set)
    points: dict[SessionKind, dict[RoundKey, dict[str, float]]] = {
        SessionKind.RACE: defaultdict(dict),
        SessionKind.SPRINT: defaultdict(dict),
    }
    for season, round_number, kind, driver_id, value in rows:
        played[(season, round_number)].add(kind)
        points[kind][(season, round_number)][driver_id] = value
    return played, points


def by_round(table: Mapping[RoundKey, Mapping[str, float]], season: int) -> DriverPoints:
    return {
        round_number: dict(values)
        for (year, round_number), values in table.items()
        if year == season
    }


def load_seasons(db: Session, min_season: int) -> dict[int, SeasonData]:
    races = db.execute(
        select(Race.season, Race.round, Race.cancelled, RaceSession.kind)
        .outerjoin(RaceSession, RaceSession.race_id == Race.id)
        .where(Race.season >= min_season)
        .order_by(Race.season, Race.round)
    ).all()
    standings_rows = db.execute(
        select(
            DriverStanding.season,
            DriverStanding.round,
            DriverStanding.driver_id,
            DriverStanding.points,
        ).where(DriverStanding.season >= min_season)
    ).all()
    played, points = points_tables(db, min_season)
    standings: dict[RoundKey, dict[str, float]] = defaultdict(dict)
    for season, round_number, driver_id, value in standings_rows:
        standings[(season, round_number)][driver_id] = value
    flags: dict[RoundKey, bool] = {}
    sprints: dict[RoundKey, bool] = defaultdict(bool)
    for season, round_number, cancelled, kind in races:
        flags[(season, round_number)] = cancelled
        sprints[(season, round_number)] |= kind is SessionKind.SPRINT
    rounds: dict[int, list[RoundInfo]] = defaultdict(list)
    for (season, round_number), cancelled in flags.items():
        completed = SessionKind.RACE in played.get((season, round_number), ())
        rounds[season].append(
            RoundInfo(round_number, sprints[(season, round_number)], completed, cancelled)
        )
    return {
        season: SeasonData(
            season,
            tuple(infos),
            by_round(points[SessionKind.RACE], season),
            by_round(points[SessionKind.SPRINT], season),
            by_round(standings, season),
        )
        for season, infos in rounds.items()
    }
