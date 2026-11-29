import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

METRIC_PRECISION = 3
PODIUM_SIZE = 3


class Basis(StrEnum):
    QUALIFYING = "qualifying"
    FORM = "form"


@dataclass(frozen=True)
class RaceRecord:
    season: int
    round: int
    finishing: Mapping[str, int | None]
    qualifying: Mapping[str, int]

    @property
    def key(self) -> tuple[int, int]:
        return (self.season, self.round)

    @property
    def completed(self) -> bool:
        return bool(self.finishing)


@dataclass(frozen=True)
class RacePrediction:
    basis: Basis
    order: tuple[str, ...]


@dataclass(frozen=True)
class RaceBacktest:
    races: int
    mean_abs_position_error: float
    spearman_mean: float | None
    winner_hit_rate: float
    podium_overlap: float


@dataclass(frozen=True)
class RaceEvaluation:
    abs_errors: tuple[int, ...]
    spearman: float | None
    winner_hit: bool
    podium_overlap: float


def completed_before(target: RaceRecord, history: Sequence[RaceRecord]) -> list[RaceRecord]:
    earlier = [race for race in history if race.key < target.key and race.completed]
    return sorted(earlier, key=lambda race: race.key)


def entry_list(target: RaceRecord, earlier: Sequence[RaceRecord]) -> list[str] | None:
    if target.qualifying:
        return list(target.qualifying)
    if earlier:
        return list(earlier[-1].finishing)
    return None


def form_score(driver_id: str, earlier: Sequence[RaceRecord], form_window: int) -> float | None:
    positions = [
        race.finishing[driver_id] for race in earlier if race.finishing.get(driver_id) is not None
    ]
    recent = positions[max(len(positions) - form_window, 0) :]
    return sum(recent) / len(recent) if recent else None


def order_by_qualifying(entries: Sequence[str], qualifying: Mapping[str, int]) -> tuple[str, ...]:
    return tuple(sorted(entries, key=lambda driver_id: (qualifying[driver_id], driver_id)))


def order_by_form(
    entries: Sequence[str],
    earlier: Sequence[RaceRecord],
    prior_positions: Mapping[str, int],
    form_window: int,
) -> tuple[str, ...]:
    def sort_key(driver_id: str) -> tuple[bool, float, float, str]:
        score = form_score(driver_id, earlier, form_window)
        prior = prior_positions.get(driver_id, math.inf)
        return (score is None, score or 0.0, prior, driver_id)

    return tuple(sorted(entries, key=sort_key))


def predict_race(
    target: RaceRecord,
    history: Sequence[RaceRecord],
    prior_positions: Mapping[str, int],
    form_window: int,
) -> RacePrediction | None:
    if form_window < 1:
        raise ValueError("form_window must be at least 1")
    earlier = completed_before(target, history)
    entries = entry_list(target, earlier)
    if entries is None:
        return None
    if target.qualifying:
        return RacePrediction(Basis.QUALIFYING, order_by_qualifying(entries, target.qualifying))
    order = order_by_form(entries, earlier, prior_positions, form_window)
    return RacePrediction(Basis.FORM, order)


def spearman(predicted: Sequence[str], actual: Mapping[str, int]) -> float | None:
    shared = [driver_id for driver_id in predicted if driver_id in actual]
    count = len(shared)
    if count < 2:
        return None
    actual_order = sorted(shared, key=lambda driver_id: (actual[driver_id], driver_id))
    actual_rank = {driver_id: rank for rank, driver_id in enumerate(actual_order, start=1)}
    squared_gaps = sum(
        (predicted_rank - actual_rank[driver_id]) ** 2
        for predicted_rank, driver_id in enumerate(shared, start=1)
    )
    return 1 - 6 * squared_gaps / (count * (count**2 - 1))


def classified_positions(race: RaceRecord) -> dict[str, int]:
    return {
        driver_id: position
        for driver_id, position in race.finishing.items()
        if position is not None
    }


def top_drivers(positions: Mapping[str, int], size: int) -> list[str]:
    ranked = sorted(positions, key=lambda driver_id: (positions[driver_id], driver_id))
    return ranked[:size]


def evaluate_prediction(order: Sequence[str], actual: Mapping[str, int]) -> RaceEvaluation | None:
    predicted_positions = {driver_id: rank for rank, driver_id in enumerate(order, start=1)}
    compared = [driver_id for driver_id in order if driver_id in actual]
    if not compared:
        return None
    abs_errors = tuple(
        abs(predicted_positions[driver_id] - actual[driver_id]) for driver_id in compared
    )
    actual_podium = set(top_drivers(actual, PODIUM_SIZE))
    predicted_podium = set(order[:PODIUM_SIZE])
    return RaceEvaluation(
        abs_errors=abs_errors,
        spearman=spearman(order, actual),
        winner_hit=top_drivers(actual, 1) == list(order[:1]),
        podium_overlap=len(actual_podium & predicted_podium) / PODIUM_SIZE,
    )


def evaluate_race(
    race: RaceRecord,
    history: Sequence[RaceRecord],
    basis: Basis,
    form_window: int,
    prior_positions: Mapping[str, int],
) -> RaceEvaluation | None:
    if basis is Basis.QUALIFYING:
        if not race.qualifying:
            return None
        target = race
    else:
        target = replace(race, qualifying={})
    prediction = predict_race(target, history, prior_positions, form_window)
    if prediction is None:
        return None
    return evaluate_prediction(prediction.order, classified_positions(race))


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def summarise(evaluations: Sequence[RaceEvaluation]) -> RaceBacktest:
    all_errors = [error for evaluation in evaluations for error in evaluation.abs_errors]
    spearmans = [e.spearman for e in evaluations if e.spearman is not None]
    return RaceBacktest(
        races=len(evaluations),
        mean_abs_position_error=round(mean(all_errors), METRIC_PRECISION),
        spearman_mean=round(mean(spearmans), METRIC_PRECISION) if spearmans else None,
        winner_hit_rate=round(mean([float(e.winner_hit) for e in evaluations]), METRIC_PRECISION),
        podium_overlap=round(mean([e.podium_overlap for e in evaluations]), METRIC_PRECISION),
    )


def backtest(
    history: Sequence[RaceRecord],
    basis: Basis,
    form_window: int,
    prior_positions_by_race: Mapping[tuple[int, int], Mapping[str, int]],
) -> RaceBacktest | None:
    completed = sorted((race for race in history if race.completed), key=lambda race: race.key)
    evaluations = [
        evaluation
        for race in completed[1:]
        if (
            evaluation := evaluate_race(
                race, history, basis, form_window, prior_positions_by_race.get(race.key, {})
            )
        )
        is not None
    ]
    return summarise(evaluations) if evaluations else None
