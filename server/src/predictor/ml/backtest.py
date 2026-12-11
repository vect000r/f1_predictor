import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

import numpy as np

from predictor.ml import params
from predictor.ml.calibrate import fit_temperature
from predictor.ml.dnf import DnfModel, build_rows, train_dnf
from predictor.ml.labels import Group, build_groups
from predictor.ml.pl_baseline import fit_plackett_luce
from predictor.ml.prob_metrics import TARGETS, FrequencyBaseline, Observation, outcomes
from predictor.ml.train import Ranker, finishing_scores, fit_ranker, select_ranker
from predictor.ml.train_config import TrainConfig
from predictor.model import records
from predictor.model.championship_sim import RoundForecast, simulate_championship
from predictor.model.features import (
    QUALI,
    RACE_POST,
    RACE_PRE,
    FeatureParams,
    FeatureState,
)
from predictor.model.points import derive_points
from predictor.model.records import History, RaceInfo, RaceKey
from predictor.model.simulate import simulate
from predictor.predictions import championship
from predictor.predictions.race import (
    RaceEvaluation,
    RaceRecord,
    evaluate_prediction,
    mean,
    order_by_form,
)

MODES = (RACE_PRE, RACE_POST, QUALI)
BASELINE_QUALIFYING = "qualifying"
BASELINE_FORM = "form"
BASELINE_PL = "plackett_luce"
STEP_RACE = "race"
STEP_SEASON = "season"
STEPS = (STEP_RACE, STEP_SEASON)
PROBABILITY_MODES = (RACE_PRE, RACE_POST)
DEFAULT_SIMULATIONS = 10_000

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


@dataclass(frozen=True)
class Checkpoint:
    season: int
    after_round: int
    model: championship.CheckpointEvaluation
    projection: championship.CheckpointEvaluation
    model_brier: float
    projection_brier: float


@dataclass
class BacktestResult:
    test_seasons: tuple[int, ...]
    step: str
    races: dict[str, list[RaceScores]] = field(default_factory=dict)
    validations: list[Validation] = field(default_factory=list)
    probabilities: dict[str, list[Observation]] = field(default_factory=dict)
    checkpoints: list[Checkpoint] = field(default_factory=list)


@dataclass(frozen=True)
class Fitted:
    group: Group
    ranker: Ranker
    temperature: float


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
    history: History,
    groups: Sequence[Group],
    mode: str,
    baselines: dict[str, Baseline],
    result: BacktestResult,
    config: TrainConfig,
    forecasts: dict[tuple[str, str, RaceKey], Fitted],
) -> list[RaceScores]:
    iterations: dict[tuple[str, int], int] = {}
    temperatures: dict[tuple[str, int], float] = {}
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
                temperatures[chosen] = fit_temperature(
                    finishing_scores(history, split.selection_valid, mode, selection)
                )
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
            ranker = fitted[objective][1]
            forecasts[(mode, objective, target.key)] = Fitted(target, ranker, temperatures[chosen])
            orders[objective] = model_order(ranker, target)
        scores = {name: score_order(order, target) for name, order in orders.items() if order}
        if len(scores) == len(orders) and all(scores.values()):
            scored.append(RaceScores(target.season, target.race.round, scores))
    return scored


def choose_objective(validations: Sequence[Validation]) -> str:
    scores = {
        objective: [
            v.score for v in validations if v.mode == RACE_POST and v.objective == objective
        ]
        for objective in params.OBJECTIVES
    }
    if not all(scores.values()):
        raise ValueError("no validation runs to choose an objective from")
    return max(params.OBJECTIVES, key=lambda objective: mean(scores[objective]))


def race_probabilities(
    history: History,
    forecasts: Sequence[Fitted],
    dnf_models: dict[int, DnfModel],
    simulations: int,
    seed: int,
) -> list[Observation]:
    by_key = {fitted.group.key: fitted for fitted in forecasts}
    baseline = FrequencyBaseline()
    observations = []
    for race in history.races:
        entries = [e for e in history.entries_for(race.key) if e.session == records.RACE]
        fitted = by_key.get(race.key)
        if fitted is None:
            scoring = len({e.position for e in entries if e.points})
        else:
            group = fitted.group
            scoring = len(derive_points(history.before(race)).race)
            simulation = simulate(
                fitted.ranker.scores(group.X),
                fitted.temperature,
                dnf_models[race.season].probabilities(group.X),
                simulations,
                scoring,
                np.random.default_rng((seed, *race.key)),
            )
            predicted = {
                "win": simulation.p_win,
                "podium": simulation.p_podium,
                "points": simulation.p_points,
                "dnf": simulation.p_dnf,
            }
            rows = {driver: i for i, driver in enumerate(group.driver_ids)}
            for entry in entries:
                if entry.driver_id not in rows:
                    continue
                actual = outcomes(entry, scoring)
                observations += [
                    Observation(
                        race.season,
                        target,
                        float(predicted[target][rows[entry.driver_id]]),
                        baseline.rate(entry.driver_id, target),
                        actual[target],
                    )
                    for target in TARGETS
                ]
        for entry in entries:
            baseline.add(entry, scoring)
    return observations


def season_data(history: History, races: Sequence[RaceInfo]) -> championship.SeasonData:
    tables: dict[str, dict[int, dict[str, float]]] = {records.RACE: {}, records.SPRINT: {}}
    for race in races:
        for entry in history.entries_for(race.key):
            if entry.session in tables and entry.points is not None:
                tables[entry.session].setdefault(race.round, {})[entry.driver_id] = entry.points
    rounds = tuple(
        championship.RoundInfo(race.round, race.has_sprint, completed=True, cancelled=False)
        for race in races
    )
    return championship.SeasonData(
        races[0].season, rounds, tables[records.RACE], tables[records.SPRINT], {}
    )


def champion_brier(chances: dict[str, float], champion: str) -> float:
    drivers = chances.keys() | {champion}
    return sum((chances.get(driver, 0.0) - (driver == champion)) ** 2 for driver in drivers)


def checkpoint(
    state: FeatureState,
    data: championship.SeasonData,
    played: Sequence[RaceInfo],
    remaining: Sequence[RaceInfo],
    history: History,
    fitted: Fitted,
    dnf_model: DnfModel,
    simulations: int,
    seed: int,
) -> Checkpoint:
    after_round = played[-1].round
    final_points = championship.current_points(data, data.rounds[-1].round)
    ranking = championship.final_order(final_points)
    current = championship.current_points(data, after_round)
    teams = {
        entry.driver_id: entry.constructor_id
        for race in played
        for entry in history.entries_for(race.key)
    }
    matrices = [state.matrix(race, (), RACE_PRE) for race in remaining]
    entrants = matrices[0].driver_ids
    latest = {
        entry.driver_id: entry.constructor_id for entry in history.entries_for(played[-1].key)
    }
    teams |= latest
    drivers = sorted(current.keys() | set(entrants))
    columns = [drivers.index(driver) for driver in entrants]
    rounds = []
    for race, matrix in zip(remaining, matrices, strict=True):
        scores = np.zeros(len(drivers))
        p_dnf = np.ones(len(drivers))
        scores[columns] = fitted.ranker.scores(matrix.X)
        p_dnf[columns] = dnf_model.probabilities(matrix.X)
        rounds.append(RoundForecast(race.has_sprint, scores, p_dnf))
    forecast = simulate_championship(
        drivers,
        current,
        teams,
        rounds,
        derive_points(history.before(remaining[0])),
        fitted.temperature,
        simulations,
        np.random.default_rng((seed, data.season, after_round)),
    )
    expected = {driver: forecast.drivers[driver].expected_points for driver in drivers}
    model_rows = [
        (driver, current.get(driver, 0.0), expected[driver], 0.0)
        for driver in sorted(drivers, key=lambda d: (-expected[d], -current.get(d, 0.0), d))
    ]
    projection_rows = championship.project_rows(data, after_round)[2]
    titles = {driver: forecast.drivers[driver].p_title for driver in drivers}
    return Checkpoint(
        data.season,
        after_round,
        championship.evaluate_checkpoint(model_rows, final_points, ranking),
        championship.evaluate_checkpoint(projection_rows, final_points, ranking),
        champion_brier(titles, ranking[0]),
        champion_brier({projection_rows[0][0]: 1.0}, ranking[0]),
    )


def championship_backtest(
    history: History,
    feature_params: FeatureParams,
    test_seasons: Sequence[int],
    forecasts: dict[RaceKey, Fitted],
    dnf_models: dict[int, DnfModel],
    simulations: int,
    seed: int,
) -> list[Checkpoint]:
    seasons: dict[int, list[RaceInfo]] = {}
    for race in history.races:
        seasons.setdefault(race.season, []).append(race)
    state = FeatureState(feature_params)
    checkpoints = []
    for race in history.races:
        state.add(race, history.entries_for(race.key), history.telemetry_for(race.key))
        races = seasons[race.season]
        position = races.index(race) + 1
        if race.season not in test_seasons or position == len(races):
            continue
        finished = all(
            any(e.session == records.RACE for e in history.entries_for(r.key)) for r in races
        )
        fitted = forecasts.get(races[position].key)
        if finished and fitted is not None:
            checkpoints.append(
                checkpoint(
                    state,
                    season_data(history, races),
                    races[:position],
                    races[position:],
                    history,
                    fitted,
                    dnf_models[race.season],
                    simulations,
                    seed,
                )
            )
    return checkpoints


def run_backtest(
    history: History,
    feature_params: FeatureParams,
    form_window: int,
    test_seasons: int = params.DEFAULT_TEST_SEASONS,
    step: str = STEP_RACE,
    config: TrainConfig | None = None,
    simulations: int = DEFAULT_SIMULATIONS,
) -> BacktestResult:
    config = config or TrainConfig()
    result = BacktestResult(seasons_under_test(history, test_seasons), step)
    form = FormBaseline(history, form_window)
    forecasts: dict[tuple[str, str, RaceKey], Fitted] = {}
    for mode in MODES:
        groups = list(build_groups(history, mode, feature_params))
        baselines: dict[str, Baseline] = {
            BASELINE_FORM: form.order,
            BASELINE_PL: lambda target, groups=groups: plackett_luce_order(groups, target),
        }
        if mode == RACE_POST:
            baselines[BASELINE_QUALIFYING] = qualifying_order
        result.races[mode] = backtest_mode(
            history, groups, mode, baselines, result, config, forecasts
        )
    objective = choose_objective(result.validations)
    chosen = {
        mode: {key: f for (m, o, key), f in forecasts.items() if (m, o) == (mode, objective)}
        for mode in PROBABILITY_MODES
    }
    rows = build_rows(history, feature_params)
    dnf_models = {
        season: train_dnf(
            rows.where(rows.seasons < season),
            int(rows.seasons[rows.seasons < season].max()),
            config,
        )
        for season in sorted({key[0] for key in chosen[RACE_PRE]})
    }
    for mode, by_key in chosen.items():
        result.probabilities[mode] = race_probabilities(
            history, list(by_key.values()), dnf_models, simulations, config.seed
        )
    result.checkpoints = championship_backtest(
        history,
        feature_params,
        result.test_seasons,
        chosen[RACE_PRE],
        dnf_models,
        simulations,
        config.seed,
    )
    return result
