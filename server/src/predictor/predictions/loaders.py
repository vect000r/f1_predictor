from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from predictor.db.models import DriverStanding, Race, RaceSession, SessionResult
from predictor.domain import SessionKind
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
