import math

import numpy as np
import pytest

from model.factories import race, result
from predictor.ml.prob_metrics import (
    FrequencyBaseline,
    Observation,
    brier,
    log_loss,
    outcomes,
    reliability,
    reliability_slope,
    summarise_probabilities,
)

PREDICTED = np.array([0.8, 0.2])
OUTCOME = np.array([1.0, 0.0])
INFO = race(2030, 1)


def test_brier_and_log_loss_on_hand_data():
    assert brier(PREDICTED, OUTCOME) == pytest.approx(0.04)
    assert log_loss(PREDICTED, OUTCOME) == pytest.approx(-math.log(0.8))
    assert math.isfinite(log_loss(np.array([0.0]), np.array([1.0])))


def test_reliability_has_ten_bins_with_observed_rates():
    table = reliability(np.array([0.05, 0.05, 0.95, 1.0]), np.array([0.0, 1.0, 1.0, 1.0]))

    assert len(table) == 10
    assert (table[0]["count"], table[0]["observed"]) == (2, 0.5)
    assert (table[9]["count"], table[9]["observed"]) == (2, 1.0)
    assert table[5] == {"from": 0.5, "to": 0.6, "count": 0, "predicted": None, "observed": None}


def test_slope_is_one_for_a_calibrated_table_and_none_for_one_bin():
    calibrated = [{"count": 10, "predicted": p, "observed": p} for p in (0.1, 0.5, 0.9)]

    assert reliability_slope(calibrated) == pytest.approx(1)
    assert reliability_slope(calibrated[:1]) is None


@pytest.mark.parametrize(("observed", "flagged"), [(0.25, False), (0.45, True)])
def test_miscalibrated_targets_are_flagged(observed, flagged):
    observations = [
        Observation(2030, "win", predicted, 0.5, index < rate * 100)
        for predicted, rate in ((0.05, 0.05), (0.25, observed))
        for index in range(100)
    ]

    summary = summarise_probabilities(observations)

    assert list(summary) == ["win"]
    assert summary["win"]["miscalibrated"] is flagged
    assert set(summary["win"]["overall"]) == {"model", "frequency"}
    assert list(summary["win"]["seasons"]) == ["2030"]


def test_outcomes_count_only_classified_finishers():
    third = result(INFO, "a", position=3)
    retired = result(INFO, "a", position=3, status_class="dnf")

    assert outcomes(third, 2) == {"win": False, "podium": True, "points": False, "dnf": False}
    assert outcomes(retired, 10) == {"win": False, "podium": False, "points": False, "dnf": True}


def test_frequency_baseline_uses_driver_history_then_the_field():
    baseline = FrequencyBaseline()
    assert baseline.rate("a", "win") == 0

    baseline.add(result(INFO, "a", position=1), 2)
    baseline.add(result(INFO, "b", position=2), 2)

    assert baseline.rate("a", "win") == 1
    assert baseline.rate("b", "win") == 0
    assert baseline.rate("new", "win") == 0.5
