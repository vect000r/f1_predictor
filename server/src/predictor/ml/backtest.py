import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from predictor.ml import params
from predictor.ml.labels import Group, build_groups
from predictor.ml.pl_baseline import fit_plackett_luce
from predictor.ml.train import Ranker, TrainConfig, fit_ranker, select_ranker
from predictor.model import records
from predictor.model.features import QUALI, RACE_POST, RACE_PRE, FeatureParams
from predictor.model.records import History
from predictor.predictions.race import (
    RaceEvaluation,
    RaceRecord,
    evaluate_prediction,
    order_by_form,
)

MODES = (RACE_PRE, RACE_POST, QUALI)
BASELINE_QUALIFYING = "qualifying"
BASELINE_FORM = "form"
BASELINE_PL = "plackett_luce"
STEP_RACE = "race"
STEP_SEASON = "season"
STEPS = (STEP_RACE, STEP_SEASON)

Baseline = Callable[[Group], tuple[str, ...] | None]


@dataclass(frozen=True)
class Score:
    evaluation: RaceEvaluation
    ndcg: dict[int, float]


@dataclass(frozen=True)
class RaceScores:
    season: int
    round: int
    contenders: dict[str, Score]


@dataclass(frozen=True)
class Validation:
    mode: str
    objective: str
    season: int
    score: float
    iterations: int


@dataclass
class BacktestResult:
    test_seasons: tuple[int, ...]
    step: str
    races: dict[str, list[RaceScores]] = field(default_factory=dict)
    validations: list[Validation] = field(default_factory=list)


@dataclass(frozen=True)
class Split:
    selection_train: list[Group]
    selection_valid: list[Group]
    fit: list[Group]


def seasons_under_test(history: History, completed: int) -> tuple[int, ...]:
    raced = sorted({entry.season for entry in history.entries if entry.session == records.RACE})
    return tuple(raced[-(completed + 1) :])


def split_for(groups: Sequence[Group], target: Group, step: str) -> Split:
    previous = [group for group in groups if group.season < target.season]
    valid_season = max((group.season for group in previous), default=None)
    fit = previous
    if step == STEP_RACE:
        fit = [group for group in groups if group.key < target.key]
    return Split(
        selection_train=[group for group in previous if group.season != valid_season],
        selection_valid=[group for group in previous if group.season == valid_season],
        fit=fit,
    )


def ndcg_at(order: Sequence[str], gains: dict[str, float], cutoff: int) -> float:
    def discounted(values: Iterable[float]) -> float:
        return sum(value / math.log2(rank + 2) for rank, value in enumerate(values))

    ideal = discounted(sorted(gains.values(), reverse=True)[:cutoff])
    if not ideal:
        return 0.0
    return discounted(gains.get(driver, 0) for driver in order[:cutoff]) / ideal


def score_order(order: Sequence[str], group: Group) -> Score | None:
    evaluation = evaluate_prediction(order, group.positions)
    if evaluation is None:
        return None
    labelled = [
        driver for driver, known in zip(group.driver_ids, group.labelled, strict=True) if known
    ]
    gains = {
        driver: params.LABEL_GAIN[label]
        for driver, label in zip(labelled, group.labels, strict=True)
    }
    compared = [driver for driver in order if driver in gains]
    return Score(evaluation, {k: ndcg_at(compared, gains, k) for k in params.NDCG_CUTOFFS})


def model_order(ranker: Ranker, group: Group) -> tuple[str, ...]:
    scores = dict(zip(group.driver_ids, ranker.scores(group.X), strict=True))
    return tuple(sorted(group.driver_ids, key=lambda driver: (-scores[driver], driver)))


def qualifying_order(group: Group) -> tuple[str, ...] | None:
    if not group.qualifying:
        return None
    return tuple(
        sorted(
            group.driver_ids,
            key=lambda driver: (group.qualifying.get(driver, math.inf), driver),
        )
    )


class FormBaseline:
    def __init__(self, history: History, window: int) -> None:
        self._window = window
        self._records: list[RaceRecord] = []
        self._standings: dict[tuple[int, int], dict[str, int]] = {}
        season, points, standings = None, {}, {}
        for race in history.races:
            if race.season != season:
                season, points = race.season, {}
            if points:
                ranked = sorted(points, key=lambda driver: (-points[driver], driver))
                standings = {driver: place for place, driver in enumerate(ranked, start=1)}
            self._standings[race.key] = standings
            entries = history.entries_for(race.key)
            finishing = {e.driver_id: e.position for e in entries if e.session == records.RACE}
            if finishing:
                self._records.append(RaceRecord(race.season, race.round, finishing, {}))
            for entry in entries:
                if entry.points is not None:
                    points[entry.driver_id] = points.get(entry.driver_id, 0) + entry.points

    def order(self, group: Group) -> tuple[str, ...]:
        earlier = [record for record in self._records if record.key < group.key]
        return order_by_form(group.driver_ids, earlier, self._standings[group.key], self._window)


def plackett_luce_order(groups: Sequence[Group], target: Group) -> tuple[str, ...]:
    first_season = target.season - params.PL_WINDOW_SEASONS
    races = [
        (group.season, group.race_order)
        for group in groups
        if group.key < target.key and group.season >= first_season
    ]
    model = fit_plackett_luce(races, target.season)
    return model.order(list(zip(target.driver_ids, target.constructor_ids, strict=True)))


def backtest_mode(
    groups: Sequence[Group],
    mode: str,
    baselines: dict[str, Baseline],
    result: BacktestResult,
    config: TrainConfig,
) -> list[RaceScores]:
    iterations: dict[tuple[str, int], int] = {}
    fitted: dict[str, tuple[tuple[int, ...], Ranker]] = {}
    scored = []
    for target in groups:
        if target.season not in result.test_seasons or (
            mode == RACE_POST and not target.qualifying
        ):
            continue
        split = split_for(groups, target, result.step)
        if not split.selection_train:
            continue
        orders = {name: baseline(target) for name, baseline in baselines.items()}
        token = target.key if result.step == STEP_RACE else (target.season,)
        for objective in params.OBJECTIVES:
            chosen = (objective, target.season)
            if chosen not in iterations:
                selection = select_ranker(
                    split.selection_train, split.selection_valid, mode, objective, config
                )
                iterations[chosen] = selection.iterations
                result.validations.append(
                    Validation(
                        mode,
                        objective,
                        split.selection_valid[0].season,
                        selection.validation_score,
                        selection.iterations,
                    )
                )
            if objective not in fitted or fitted[objective][0] != token:
                ranker = fit_ranker(split.fit, mode, objective, iterations[chosen], config)
                fitted[objective] = (token, ranker)
            orders[objective] = model_order(fitted[objective][1], target)
        scores = {name: score_order(order, target) for name, order in orders.items() if order}
        if len(scores) == len(orders) and all(scores.values()):
            scored.append(RaceScores(target.season, target.race.round, scores))
    return scored


def run_backtest(
    history: History,
    feature_params: FeatureParams,
    form_window: int,
    test_seasons: int = params.DEFAULT_TEST_SEASONS,
    step: str = STEP_RACE,
    config: TrainConfig | None = None,
) -> BacktestResult:
    config = config or TrainConfig()
    result = BacktestResult(seasons_under_test(history, test_seasons), step)
    form = FormBaseline(history, form_window)
    for mode in MODES:
        groups = list(build_groups(history, mode, feature_params))
        baselines: dict[str, Baseline] = {
            BASELINE_FORM: form.order,
            BASELINE_PL: lambda target, groups=groups: plackett_luce_order(groups, target),
        }
        if mode == RACE_POST:
            baselines[BASELINE_QUALIFYING] = qualifying_order
        result.races[mode] = backtest_mode(groups, mode, baselines, result, config)
    return result
