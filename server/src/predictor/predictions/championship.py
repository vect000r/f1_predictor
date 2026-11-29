from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass

POINTS_PRECISION = 1

DriverPoints = Mapping[int, Mapping[str, float]]


@dataclass(frozen=True)
class RoundInfo:
    round: int
    has_sprint: bool
    completed: bool
    cancelled: bool


@dataclass(frozen=True)
class SeasonData:
    season: int
    rounds: tuple[RoundInfo, ...]
    race_points: DriverPoints
    sprint_points: DriverPoints
    standings_points: DriverPoints


@dataclass(frozen=True)
class ProjectionEntry:
    driver_id: str
    projected_position: int
    current_points: float
    projected_points: float
    points_per_race: float


@dataclass(frozen=True)
class Projection:
    after_round: int
    remaining_races: int
    remaining_sprints: int
    entries: tuple[ProjectionEntry, ...]


def is_complete(season: SeasonData) -> bool:
    active = [info for info in season.rounds if not info.cancelled]
    return bool(active) and all(info.completed for info in active)


def last_completed_round(season: SeasonData) -> int:
    return max((info.round for info in season.rounds if info.completed), default=0)


def summed_points(season: SeasonData, after_round: int) -> dict[str, float]:
    totals: defaultdict[str, float] = defaultdict(float)
    for table in (season.race_points, season.sprint_points):
        for round_number, points in table.items():
            if round_number <= after_round:
                for driver_id, value in points.items():
                    totals[driver_id] += value
    return dict(totals)


def current_points(season: SeasonData, after_round: int) -> Mapping[str, float]:
    return season.standings_points.get(after_round) or summed_points(season, after_round)


def mean_points(table: DriverPoints, driver_id: str, rounds: list[RoundInfo]) -> float:
    if not rounds:
        return 0.0
    return sum(table.get(info.round, {}).get(driver_id, 0.0) for info in rounds) / len(rounds)


def project(season: SeasonData, after_round: int) -> Projection:
    if not 1 <= after_round <= last_completed_round(season):
        raise ValueError("after_round must be between 1 and the last completed round")
    played = [info for info in season.rounds if info.completed and info.round <= after_round]
    played_sprints = [info for info in played if info.has_sprint]
    remaining = [info for info in season.rounds if not info.cancelled and info.round > after_round]
    remaining_races = len(remaining)
    remaining_sprints = sum(info.has_sprint for info in remaining)
    standings = current_points(season, after_round)
    rows = []
    for driver_id, current in standings.items():
        per_race = mean_points(season.race_points, driver_id, played)
        per_sprint = mean_points(season.sprint_points, driver_id, played_sprints)
        projected = current + remaining_races * per_race + remaining_sprints * per_sprint
        rows.append((driver_id, current, projected, per_race))
    rows.sort(key=lambda row: (-row[2], -row[1], row[0]))
    entries = tuple(
        ProjectionEntry(
            driver_id=driver_id,
            projected_position=position,
            current_points=round(current, POINTS_PRECISION),
            projected_points=round(projected, POINTS_PRECISION),
            points_per_race=round(per_race, POINTS_PRECISION),
        )
        for position, (driver_id, current, projected, per_race) in enumerate(rows, start=1)
    )
    return Projection(after_round, remaining_races, remaining_sprints, entries)
