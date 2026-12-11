import time
import tracemalloc

import numpy as np
import pytest

from predictor.model.simulate import draw_races, simulate

SCORES = np.array([2.0, 1.0, 0.0, -1.0, -2.0])


def run(scores=SCORES, temperature=1.0, p_dnf=None, sims=20_000, seed=1):
    p_dnf = np.zeros(len(scores)) if p_dnf is None else p_dnf
    return simulate(scores, temperature, p_dnf, sims, 3, np.random.default_rng(seed))


def test_probabilities_are_consistent_and_follow_the_scores():
    result = run(p_dnf=np.full(5, 0.1))

    assert result.p_win.sum() == pytest.approx(1, abs=1e-9)
    assert result.p_podium.sum() == pytest.approx(3, abs=1e-9)
    assert result.p_points.sum() == pytest.approx(3, abs=1e-9)
    np.testing.assert_allclose(result.position_matrix.sum(axis=0), 1)
    np.testing.assert_allclose(result.position_matrix.sum(axis=1), 1)
    assert np.all(np.diff(result.p_win) < 0)
    assert np.all(np.diff(result.expected_position) > 0)
    np.testing.assert_allclose(result.p_dnf, 0.1, atol=0.01)


def test_win_probability_matches_plackett_luce():
    expected = np.exp(SCORES) / np.exp(SCORES).sum()

    np.testing.assert_allclose(run(sims=100_000).p_win, expected, atol=0.01)


def test_same_seed_same_result():
    np.testing.assert_array_equal(run().position_matrix, run().position_matrix)
    assert not np.array_equal(run().position_matrix, run(seed=2).position_matrix)


def test_temperature_controls_certainty():
    np.testing.assert_allclose(run(temperature=1000).p_win, 0.2, atol=0.02)
    np.testing.assert_allclose(run(temperature=0.001).position_matrix, np.eye(5))


def test_retired_cars_finish_behind_every_finisher():
    p_dnf = np.array([1.0, 0.0, 1.0, 0.0, 0.0])

    draws = draw_races(SCORES, 1.0, p_dnf, 500, np.random.default_rng(1))

    assert draws.ranks[:, [1, 3, 4]].max() == 2
    assert draws.ranks[:, [0, 2]].min() == 3
    result = run(temperature=0.001, p_dnf=p_dnf)
    np.testing.assert_array_equal(result.expected_position, [4, 1, 5, 2, 3])


def test_invalid_input_is_rejected():
    with pytest.raises(ValueError, match="positive"):
        run(temperature=0)


def test_a_full_grid_is_fast_and_small():
    scores = np.linspace(1, -1, 22)
    tracemalloc.start()
    run(scores, sims=10_000)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    started = time.perf_counter()
    run(scores, sims=10_000)

    assert time.perf_counter() - started < 0.5
    assert peak < 30_000_000
