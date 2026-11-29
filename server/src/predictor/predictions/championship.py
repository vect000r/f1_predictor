from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from predictor.predictions.race import METRIC_PRECISION, mean

POINTS_PRECISION = 1

DriverPoints = Mapping[int, Mapping[str, float]]
ProjectedRow = tuple[str, float, float, float]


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


def remaining_rounds_using_final_calendar(season: SeasonData, after_round: int) -> list[RoundInfo]:
    return [info for info in season.rounds if not info.cancelled and info.round > after_round]


def project_rows(season: SeasonData, after_round: int) -> tuple[int, int, list[ProjectedRow]]:
    if not 1 <= after_round <= last_completed_round(season):
        raise ValueError("after_round must be between 1 and the last completed round")
    played = [info for info in season.rounds if info.completed and info.round <= after_round]
    played_sprints = [info for info in played if info.has_sprint]
    remaining = remaining_rounds_using_final_calendar(season, after_round)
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
    return remaining_races, remaining_sprints, rows


def project(season: SeasonData, after_round: int) -> Projection:
    remaining_races, remaining_sprints, rows = project_rows(season, after_round)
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


@dataclass(frozen=True)
class ChampionshipBacktest:
    checkpoints: int
    mean_abs_points_error: float
    mean_abs_position_error: float
    champion_hit_rate: float


@dataclass(frozen=True)
class CheckpointEvaluation:
    abs_points_errors: tuple[float, ...]
    abs_position_errors: tuple[int, ...]
    champion_hit: bool


def final_order(points: Mapping[str, float]) -> list[str]:
    return sorted(points, key=lambda driver_id: (-points[driver_id], driver_id))


def evaluate_checkpoint(
    rows: Sequence[ProjectedRow], final_points: Mapping[str, float], final_ranking: list[str]
) -> CheckpointEvaluation | None:
    final_positions = {driver_id: position for position, driver_id in enumerate(final_ranking, 1)}
    compared = [
        (position, driver_id, projected)
        for position, (driver_id, _, projected, _) in enumerate(rows, start=1)
        if driver_id in final_points
    ]
    if not compared:
        return None
    return CheckpointEvaluation(
        abs_points_errors=tuple(abs(projected - final_points[d]) for _, d, projected in compared),
        abs_position_errors=tuple(
            abs(position - final_positions[d]) for position, d, _ in compared
        ),
        champion_hit=rows[0][0] == final_ranking[0],
    )


def evaluate_season(season: SeasonData) -> list[CheckpointEvaluation]:
    last_round = last_completed_round(season)
    final_points = current_points(season, last_round)
    if not final_points:
        return []
    final_ranking = final_order(final_points)
    checkpoint_rounds = [
        info.round
        for info in season.rounds
        if info.completed and not info.cancelled and info.round < last_round
    ]
    evaluations = (
        evaluate_checkpoint(project_rows(season, after_round)[2], final_points, final_ranking)
        for after_round in checkpoint_rounds
    )
    return [evaluation for evaluation in evaluations if evaluation is not None]


def summarise(evaluations: Sequence[CheckpointEvaluation]) -> ChampionshipBacktest:
    points_errors = [error for e in evaluations for error in e.abs_points_errors]
    position_errors = [error for e in evaluations for error in e.abs_position_errors]
    return ChampionshipBacktest(
        checkpoints=len(evaluations),
        mean_abs_points_error=round(mean(points_errors), METRIC_PRECISION),
        mean_abs_position_error=round(mean(position_errors), METRIC_PRECISION),
        champion_hit_rate=round(
            mean([float(e.champion_hit) for e in evaluations]), METRIC_PRECISION
        ),
    )


def backtest(seasons: Sequence[SeasonData]) -> ChampionshipBacktest | None:
    evaluations = [
        evaluation
        for season in seasons
        if is_complete(season)
        for evaluation in evaluate_season(season)
    ]
    return summarise(evaluations) if evaluations else None
