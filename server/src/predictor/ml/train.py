import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np

from predictor.ml import params
from predictor.ml.calibrate import fit_temperature
from predictor.ml.dnf import DnfModel, build_rows, train_dnf
from predictor.ml.labels import Group, build_groups
from predictor.ml.train_config import TrainConfig
from predictor.model.features import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    QUALI,
    RACE_POST,
    FeatureParams,
)
from predictor.model.points import PointsScheme, derive_points
from predictor.model.records import FINISHED, LAPPED, QUALIFYING, RACE, History

CLASSIFIED = (FINISHED, LAPPED)


@dataclass(frozen=True)
class Ranker:
    booster: lgb.Booster
    iterations: int
    validation_score: float | None = None

    def scores(self, X: np.ndarray) -> np.ndarray:
        return self.booster.predict(X, num_iteration=self.iterations)


@dataclass(frozen=True)
class Training:
    objective: str
    models: dict[str, Ranker]
    temperatures: dict[str, float]
    dnf: DnfModel
    points: PointsScheme


def booster_params(objective: str, config: TrainConfig) -> dict:
    return {
        "objective": objective,
        "metric": "ndcg",
        "eval_at": list(params.EVAL_AT),
        "label_gain": list(params.LABEL_GAIN),
        "lambdarank_truncation_level": params.LAMBDARANK_TRUNCATION_LEVEL,
        "learning_rate": params.LEARNING_RATE,
        "num_leaves": params.NUM_LEAVES,
        "min_data_in_leaf": config.min_data_in_leaf,
        "feature_fraction": params.FEATURE_FRACTION,
        "bagging_fraction": params.BAGGING_FRACTION,
        "bagging_freq": params.BAGGING_FREQUENCY,
        "lambda_l2": params.LAMBDA_L2,
        "seed": config.seed,
        "deterministic": True,
        "force_row_wise": True,
        "num_threads": config.num_threads,
        "verbosity": -1,
    }


def sample_weights(groups: Sequence[Group], mode: str) -> np.ndarray:
    latest = max(group.season for group in groups)
    half_life = params.WEIGHT_HALF_LIFE_BY_MODE.get(mode, params.WEIGHT_HALF_LIFE_SEASONS)
    return np.concatenate(
        [
            np.full(len(group.labels), 0.5 ** ((latest - group.season) / half_life))
            for group in groups
        ]
    )


def dataset(
    groups: Sequence[Group], mode: str, settings: dict, reference: lgb.Dataset | None = None
) -> lgb.Dataset:
    return lgb.Dataset(
        np.vstack([group.X[group.labelled] for group in groups]),
        label=np.concatenate([group.labels for group in groups]),
        group=[len(group.labels) for group in groups],
        weight=sample_weights(groups, mode),
        feature_name=list(FEATURE_NAMES[mode]),
        params=settings,
        reference=reference,
    )


class FlooredEarlyStopping:
    def __init__(self, floor: int, patience: int) -> None:
        self.floor = floor
        self.patience = patience
        self.iterations = 0
        self.score = float("-inf")
        self.results: list = []

    def __call__(self, env: lgb.callback.CallbackEnv) -> None:
        round_number = env.iteration + 1
        if round_number < self.floor:
            return
        score = next(
            result[2]
            for result in env.evaluation_result_list
            if result[1] == params.SELECTION_METRIC
        )
        if score > self.score:
            self.iterations, self.score = round_number, float(score)
            self.results = list(env.evaluation_result_list)
        elif round_number - self.iterations >= self.patience:
            raise lgb.callback.EarlyStopException(self.iterations - 1, self.results)


def select_ranker(
    train: Sequence[Group],
    valid: Sequence[Group],
    mode: str,
    objective: str,
    config: TrainConfig,
) -> Ranker:
    if not train or not valid:
        raise ValueError("early stopping needs training and validation races")
    settings = booster_params(objective, config)
    training = dataset(train, mode, settings)
    stopping = FlooredEarlyStopping(
        min(config.min_boost_round, config.num_boost_round), config.early_stopping_rounds
    )
    booster = lgb.train(
        settings,
        training,
        num_boost_round=config.num_boost_round,
        valid_sets=[dataset(valid, mode, settings, training)],
        valid_names=["valid"],
        callbacks=[stopping],
    )
    return Ranker(booster, stopping.iterations, stopping.score)


def fit_ranker(
    groups: Sequence[Group], mode: str, objective: str, iterations: int, config: TrainConfig
) -> Ranker:
    settings = booster_params(objective, config)
    booster = lgb.train(settings, dataset(groups, mode, settings), num_boost_round=iterations)
    return Ranker(booster, iterations)


def finishing_scores(
    history: History, groups: Sequence[Group], mode: str, ranker: Ranker
) -> list[np.ndarray]:
    session = QUALIFYING if mode == QUALI else RACE
    orders = []
    for group in groups:
        positions = {
            entry.driver_id: entry.position
            for entry in history.entries_for(group.key)
            if entry.session == session
            and entry.status_class in CLASSIFIED
            and entry.position is not None
        }
        scores = dict(zip(group.driver_ids, ranker.scores(group.X), strict=True))
        finishers = sorted(positions.keys() & scores.keys(), key=positions.get)
        orders.append(np.array([scores[driver] for driver in finishers]))
    return orders


def train_final(history: History, feature_params: FeatureParams, config: TrainConfig) -> Training:
    groups = {mode: list(build_groups(history, mode, feature_params)) for mode in FEATURE_NAMES}
    selections = {}
    validation = {}
    for mode, mode_groups in groups.items():
        latest = max((group.season for group in mode_groups), default=None)
        previous = [group for group in mode_groups if group.season != latest]
        valid_season = max((group.season for group in previous), default=None)
        validation[mode] = [group for group in previous if group.season == valid_season]
        for objective in params.OBJECTIVES:
            selections[(mode, objective)] = select_ranker(
                [group for group in previous if group.season != valid_season],
                validation[mode],
                mode,
                objective,
                config,
            )
    objective = max(
        params.OBJECTIVES, key=lambda name: selections[(RACE_POST, name)].validation_score
    )
    models = {
        mode: fit_ranker(
            mode_groups, mode, objective, selections[(mode, objective)].iterations, config
        )
        for mode, mode_groups in groups.items()
    }
    temperatures = {
        mode: fit_temperature(
            finishing_scores(history, validation[mode], mode, selections[(mode, objective)])
        )
        for mode in models
    }
    rows = build_rows(history, feature_params)
    dnf = train_dnf(rows, validation[RACE_POST][0].season, config)
    return Training(objective, models, temperatures, dnf, derive_points(history))


def write_models(training: Training, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for mode, ranker in training.models.items():
        ranker.booster.save_model(directory / f"{mode}.txt", num_iteration=ranker.iterations)
    training.dnf.booster.save_model(directory / "dnf.txt", num_iteration=training.dnf.iterations)
    calibration = {
        "temperature": training.temperatures,
        "dnf": {"a": training.dnf.a, "b": training.dnf.b},
        "points": asdict(training.points),
    }
    (directory / "calibration.json").write_text(json.dumps(calibration, indent=2) + "\n")
    summary = {
        "objective": training.objective,
        "iterations": {mode: ranker.iterations for mode, ranker in training.models.items()},
        "feature_names": {mode: list(FEATURE_NAMES[mode]) for mode in training.models},
        "feature_schema": FEATURE_SCHEMA_VERSION,
    }
    (directory / "train.json").write_text(json.dumps(summary, indent=2) + "\n")
