import numpy as np
import pytest

from ml.synthetic import CONFIG
from model.factories import PARAMS, history, race, result
from predictor.ml.dnf import COLUMNS, RELIABILITY_FEATURES, DnfRows, build_rows, train_dnf
from predictor.model.features import FEATURE_NAMES, RACE_POST, RACE_PRE


def rows():
    rng = np.random.default_rng(2)
    X = rng.random((600, len(RELIABILITY_FEATURES)))
    retired = rng.random(600) < X[:, 0]
    return DnfRows(X, retired, np.repeat([2030, 2031, 2032], 200))


def test_model_learns_which_rows_retire():
    model = train_dnf(rows(), 2032, CONFIG)
    matrix = np.zeros((2, len(FEATURE_NAMES[RACE_PRE])))
    matrix[:, COLUMNS[0]] = [0.05, 0.95]

    low, high = model.probabilities(matrix)

    assert 0 < low < high < 1


def test_reliability_columns_are_the_same_before_and_after_qualifying():
    for column, name in zip(COLUMNS, RELIABILITY_FEATURES, strict=True):
        assert FEATURE_NAMES[RACE_POST][column] == name


def test_only_starters_are_rows_and_only_dnf_is_positive():
    first, second = race(2030, 1), race(2030, 2)
    statuses = {"a": "finished", "b": "dnf", "c": "dns", "d": "lapped"}
    entries = [
        [
            result(info, d, position=i, status_class=s)
            for i, (d, s) in enumerate(statuses.items(), 1)
        ]
        for info in (first, second)
    ]

    built = build_rows(history((first, entries[0]), (second, entries[1])), PARAMS)

    assert built.retired.tolist() == [False, True, False]
    assert built.seasons.tolist() == [2030] * 3
    assert built.X.shape == (3, len(RELIABILITY_FEATURES))


def test_training_needs_a_season_before_the_validation_season():
    with pytest.raises(ValueError, match="DNF"):
        train_dnf(rows(), 2030, CONFIG)
