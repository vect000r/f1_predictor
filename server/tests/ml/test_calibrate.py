import numpy as np
import pytest

from predictor.ml.calibrate import fit_platt, fit_temperature, platt


@pytest.mark.parametrize("temperature", [0.5, 2.0])
def test_recovers_a_known_temperature(temperature):
    rng = np.random.default_rng(4)
    races = []
    for _ in range(800):
        scores = rng.normal(0, 2, 10)
        order = np.argsort(-(scores / temperature + rng.gumbel(size=10)))
        races.append(scores[order])

    assert fit_temperature(races) == pytest.approx(temperature, rel=0.1)


def test_temperature_follows_the_front_of_the_field():
    rng = np.random.default_rng(4)
    races = []
    for _ in range(400):
        scores = rng.normal(0, 2, 10)
        order = np.argsort(-(scores + 0.2 * rng.gumbel(size=10)))
        order[3:] = rng.permutation(order[3:])
        races.append(scores[order])

    assert fit_temperature(races, depth=3) < 0.5 * fit_temperature(races, depth=10)
    assert fit_temperature(races) == fit_temperature(races, depth=3)


def test_temperature_needs_a_finishing_order():
    with pytest.raises(ValueError, match="finishing order"):
        fit_temperature([np.array([1.0])])


def test_platt_recovers_a_known_sigmoid():
    rng = np.random.default_rng(4)
    raw = rng.normal(0, 2, 20_000)
    outcomes = rng.random(len(raw)) < platt(raw, 1.5, -1.0)

    a, b = fit_platt(raw, outcomes)

    assert a == pytest.approx(1.5, abs=0.1)
    assert b == pytest.approx(-1.0, abs=0.1)
    assert type(a) is type(b) is float


def test_platt_stays_finite_without_any_positive():
    a, b = fit_platt(np.array([0.0, 1.0, 2.0]), np.zeros(3, dtype=bool))

    assert np.all(platt(np.array([0.0, 2.0]), a, b) < 0.5)


def test_platt_needs_examples():
    with pytest.raises(ValueError, match="examples"):
        fit_platt(np.array([]), np.array([]))
