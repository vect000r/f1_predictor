import json
from dataclasses import replace

import lightgbm as lgb
import numpy as np
import pytest

from ml.synthetic import CONFIG, seasons
from model.factories import PARAMS
from predictor.ml import params
from predictor.ml.__main__ import main
from predictor.ml.dnf import RELIABILITY_FEATURES
from predictor.ml.labels import build_groups
from predictor.ml.train import (
    booster_params,
    dataset,
    sample_weights,
    select_ranker,
    train_final,
    write_models,
)
from predictor.model.features import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    QUALI,
    RACE_POST,
    RACE_PRE,
)


@pytest.fixture(scope="module")
def groups():
    return list(build_groups(seasons(), RACE_POST, PARAMS))


def split(groups):
    return (
        [group for group in groups if group.season < 2033],
        [group for group in groups if group.season == 2033],
    )


def test_dataset_groups_match_the_races(groups):
    built = dataset(groups, RACE_POST, booster_params("lambdarank", CONFIG)).construct()

    assert built.get_group().tolist() == [len(group.labels) for group in groups]
    assert built.num_data() == sum(len(group.labels) for group in groups)


@pytest.mark.parametrize(("mode", "half_life"), [(RACE_PRE, 12.0), (RACE_POST, 6.0), (QUALI, 6.0)])
def test_recent_races_weigh_more(groups, mode, half_life):
    weights = sample_weights(groups, mode)

    assert weights[-1] == 1.0
    assert weights[0] == pytest.approx(0.5 ** (3 / half_life))
    assert np.all(np.diff(weights) >= 0)


@pytest.mark.parametrize("objective", params.OBJECTIVES)
def test_selection_is_deterministic_and_respects_the_round_floor(groups, objective):
    train, valid = split(groups)

    first = select_ranker(train, valid, RACE_POST, objective, CONFIG)
    second = select_ranker(train, valid, RACE_POST, objective, CONFIG)

    assert CONFIG.min_boost_round <= first.iterations <= CONFIG.num_boost_round
    assert (first.iterations, first.validation_score) == (
        second.iterations,
        second.validation_score,
    )
    np.testing.assert_array_equal(first.scores(valid[0].X), second.scores(valid[0].X))


def test_training_stops_once_the_validation_score_stalls(groups):
    train, valid = split(groups)
    config = replace(CONFIG, num_boost_round=200, early_stopping_rounds=3)

    ranker = select_ranker(train, valid, RACE_POST, "lambdarank", config)

    assert ranker.booster.current_iteration() < 200
    assert ranker.booster.current_iteration() - ranker.iterations <= 3


def test_selection_needs_a_validation_season(groups):
    with pytest.raises(ValueError, match="validation"):
        select_ranker(groups, [], RACE_POST, "lambdarank", CONFIG)


def test_final_models_are_written_with_their_description(tmp_path):
    training = train_final(seasons(), PARAMS, CONFIG)

    write_models(training, tmp_path)

    summary = json.loads((tmp_path / "train.json").read_text())
    assert summary["objective"] in params.OBJECTIVES
    calibration = json.loads((tmp_path / "calibration.json").read_text())
    assert set(calibration["temperature"]) == set(FEATURE_NAMES)
    assert all(value > 0 for value in calibration["temperature"].values())
    assert set(calibration["dnf"]) == {"a", "b"}
    assert calibration["points"]["race"] == [8, 7, 6, 5, 4, 3, 2, 1]
    assert lgb.Booster(model_file=tmp_path / "dnf.txt").feature_name() == list(RELIABILITY_FEATURES)
    assert summary["feature_schema"] == FEATURE_SCHEMA_VERSION
    assert set(summary["iterations"]) == set(FEATURE_NAMES)
    for mode, names in FEATURE_NAMES.items():
        booster = lgb.Booster(model_file=tmp_path / f"{mode}.txt")
        assert booster.feature_name() == list(names) == summary["feature_names"][mode]
        assert booster.num_trees() == summary["iterations"][mode]


def test_train_command_reports_a_missing_store(tmp_path, capsys):
    code = main(["train", "--store", str(tmp_path / "none.sqlite"), "--out", str(tmp_path)])

    assert code == 1
    assert capsys.readouterr().out.strip() == "train failed: FileNotFoundError"
