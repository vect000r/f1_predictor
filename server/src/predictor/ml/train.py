import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np

from predictor.ml import params
from predictor.ml.labels import Group, build_groups
from predictor.model.features import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    RACE_POST,
    FeatureParams,
)
from predictor.model.records import History


@dataclass(frozen=True)
class TrainConfig:
    num_boost_round: int = params.NUM_BOOST_ROUND
    min_boost_round: int = params.MIN_BOOST_ROUND
    early_stopping_rounds: int = params.EARLY_STOPPING_ROUNDS
    min_data_in_leaf: int = params.MIN_DATA_IN_LEAF
    num_threads: int = params.NUM_THREADS
    seed: int = params.SEED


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


def sample_weights(groups: Sequence[Group]) -> np.ndarray:
    latest = max(group.season for group in groups)
    return np.concatenate(
        [
            np.full(
                len(group.labels),
                0.5 ** ((latest - group.season) / params.WEIGHT_HALF_LIFE_SEASONS),
            )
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
        weight=sample_weights(groups),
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


def train_final(history: History, feature_params: FeatureParams, config: TrainConfig) -> Training:
    groups = {mode: list(build_groups(history, mode, feature_params)) for mode in FEATURE_NAMES}
    selections = {}
    for mode, mode_groups in groups.items():
        latest = max((group.season for group in mode_groups), default=None)
        previous = [group for group in mode_groups if group.season != latest]
        valid_season = max((group.season for group in previous), default=None)
        for objective in params.OBJECTIVES:
            selections[(mode, objective)] = select_ranker(
                [group for group in previous if group.season != valid_season],
                [group for group in previous if group.season == valid_season],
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
    return Training(objective, models)


def write_models(training: Training, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for mode, ranker in training.models.items():
        ranker.booster.save_model(directory / f"{mode}.txt", num_iteration=ranker.iterations)
    summary = {
        "objective": training.objective,
        "iterations": {mode: ranker.iterations for mode, ranker in training.models.items()},
        "feature_names": {mode: list(FEATURE_NAMES[mode]) for mode in training.models},
        "feature_schema": FEATURE_SCHEMA_VERSION,
    }
    (directory / "train.json").write_text(json.dumps(summary, indent=2) + "\n")
