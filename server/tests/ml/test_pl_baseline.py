import numpy as np
import pytest

from predictor.ml.pl_baseline import fit_plackett_luce, log_likelihood

DRIVER_STRENGTH = {"ada": 1.5, "bo": 0.5, "cy": -0.5, "dee": -1.5}


def sampled_races(count, season=2030):
    rng = np.random.default_rng(5)
    races = []
    for _ in range(count):
        noisy = {name: value + rng.gumbel() for name, value in DRIVER_STRENGTH.items()}
        order = sorted(noisy, key=noisy.get, reverse=True)
        races.append((season, [(name, f"team-{name}") for name in order]))
    return races


def test_recovers_known_strengths():
    model = fit_plackett_luce(sampled_races(600), 2030, penalty=0.01)
    combined = {name: model.strength((name, f"team-{name}")) for name in DRIVER_STRENGTH}
    centre = np.mean(list(combined.values()))

    for name, expected in DRIVER_STRENGTH.items():
        assert combined[name] - centre == pytest.approx(expected, abs=0.2)
    assert model.order([(name, f"team-{name}") for name in sorted(combined, reverse=True)]) == (
        "ada",
        "bo",
        "cy",
        "dee",
    )


def test_recent_seasons_outweigh_old_ones():
    old = [(2025, [("ada", "red"), ("bo", "blue")])] * 10
    new = [(2030, [("bo", "blue"), ("ada", "red")])] * 3

    model = fit_plackett_luce(old + new, 2030, half_life=1)

    assert model.order([("ada", "red"), ("bo", "blue")]) == ("bo", "ada")


def test_unknown_entrants_are_neutral_and_empty_history_is_allowed():
    model = fit_plackett_luce([], 2030)

    assert model.order([("zed", "new"), ("ada", "red")]) == ("ada", "zed")


def test_gradient_matches_a_numerical_estimate():
    strengths = np.array([0.3, -0.2, 0.9, 0.0])
    _, gradient = log_likelihood(strengths)
    step = 1e-6

    numerical = [
        (log_likelihood(strengths + step * unit)[0] - log_likelihood(strengths - step * unit)[0])
        / (2 * step)
        for unit in np.eye(len(strengths))
    ]

    np.testing.assert_allclose(gradient, numerical, rtol=1e-5)
