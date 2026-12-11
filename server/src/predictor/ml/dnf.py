from dataclasses import dataclass

import lightgbm as lgb
import numpy as np

from predictor.ml import params
from predictor.ml.calibrate import fit_platt, platt
from predictor.ml.train_config import TrainConfig
from predictor.model import records
from predictor.model.features import FEATURE_NAMES, RACE_PRE, FeatureParams, build_all
from predictor.model.records import History

RELIABILITY_FEATURES = (
    "form_dnf_rate",
    "team_dnf_rate",
    "career_starts",
    "team_starts",
    "is_rookie",
    "circuit_driver_finish",
    "circuit_team_finish",
    "circuit_overtaking_difficulty",
)
COLUMNS = [FEATURE_NAMES[RACE_PRE].index(name) for name in RELIABILITY_FEATURES]
STARTED = (records.FINISHED, records.LAPPED, records.DNF)


@dataclass(frozen=True)
class DnfRows:
    X: np.ndarray
    retired: np.ndarray
    seasons: np.ndarray

    def where(self, mask: np.ndarray) -> "DnfRows":
        return DnfRows(self.X[mask], self.retired[mask], self.seasons[mask])


@dataclass(frozen=True)
class DnfModel:
    booster: lgb.Booster
    iterations: int
    a: float
    b: float

    def probabilities(self, matrix: np.ndarray) -> np.ndarray:
        raw = self.booster.predict(
            matrix[:, COLUMNS], num_iteration=self.iterations, raw_score=True
        )
        return platt(raw, self.a, self.b)


def build_rows(history: History, feature_params: FeatureParams) -> DnfRows:
    blocks, retired, seasons = [], [], []
    for race, matrix in build_all(history, RACE_PRE, feature_params):
        statuses = {
            entry.driver_id: entry.status_class
            for entry in history.entries_for(race.key)
            if entry.session == records.RACE and entry.status_class in STARTED
        }
        rows = [i for i, driver in enumerate(matrix.driver_ids) if driver in statuses]
        blocks.append(matrix.X[np.ix_(rows, COLUMNS)])
        retired += [statuses[matrix.driver_ids[i]] == records.DNF for i in rows]
        seasons += [race.season] * len(rows)
    X = np.vstack(blocks) if blocks else np.empty((0, len(COLUMNS)))
    return DnfRows(X, np.array(retired, dtype=bool), np.array(seasons, dtype=int))


def booster_params(config: TrainConfig) -> dict:
    return {
        "objective": "binary",
        "metric": "binary_logloss",
        "learning_rate": params.LEARNING_RATE,
        "num_leaves": params.DNF_NUM_LEAVES,
        "min_data_in_leaf": config.min_data_in_leaf,
        "lambda_l2": params.LAMBDA_L2,
        "seed": config.seed,
        "deterministic": True,
        "force_row_wise": True,
        "num_threads": config.num_threads,
        "verbosity": -1,
    }


def dataset(rows: DnfRows, settings: dict, reference: lgb.Dataset | None = None) -> lgb.Dataset:
    return lgb.Dataset(
        rows.X,
        label=rows.retired.astype(int),
        feature_name=list(RELIABILITY_FEATURES),
        params=settings,
        reference=reference,
    )


def train_dnf(rows: DnfRows, valid_season: int, config: TrainConfig) -> DnfModel:
    train = rows.where(rows.seasons < valid_season)
    valid = rows.where(rows.seasons == valid_season)
    if not len(train.X) or not len(valid.X):
        raise ValueError("the DNF model needs training and validation races")
    settings = booster_params(config)
    training = dataset(train, settings)
    selection = lgb.train(
        settings,
        training,
        num_boost_round=config.num_boost_round,
        valid_sets=[dataset(valid, settings, training)],
        callbacks=[lgb.early_stopping(config.early_stopping_rounds, verbose=False)],
    )
    iterations = selection.best_iteration or selection.current_iteration()
    raw = selection.predict(valid.X, num_iteration=iterations, raw_score=True)
    a, b = fit_platt(raw, valid.retired)
    booster = lgb.train(settings, dataset(rows, settings), num_boost_round=iterations)
    return DnfModel(booster, iterations, a, b)
