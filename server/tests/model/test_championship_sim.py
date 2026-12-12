import numpy as np
import pytest

from predictor.model.championship_sim import RoundForecast, simulate_championship
from predictor.model.points import PointsScheme

DRIVERS = ("ada", "bo", "cy", "dee")
TEAMS = {"ada": "red", "bo": "red", "cy": "blue", "dee": "blue"}
SCHEME = PointsScheme(race=(10.0, 6.0, 4.0, 2.0), sprint=(3.0, 2.0, 1.0))


def forecast(sprint=False, scores=(0.0, 0.0, 0.0, 0.0), p_dnf=(0.0, 0.0, 0.0, 0.0)):
    return RoundForecast(sprint, np.array(scores), np.array(p_dnf))


def run(points, rounds, temperature=1.0, **options):
    return simulate_championship(
        DRIVERS,
        points,
        TEAMS,
        rounds,
        SCHEME,
        temperature,
        4000,
        np.random.default_rng(1),
        **options,
    )


def test_completed_season_gives_certain_titles():
    result = run({"ada": 30, "bo": 20, "cy": 25, "dee": 1}, [])

    assert [result.drivers[d].p_title for d in DRIVERS] == [1, 0, 0, 0]
    assert [result.drivers[d].p_top3 for d in DRIVERS] == [1, 1, 1, 0]
    assert result.constructors["red"].p_title == 1
    assert result.constructors["red"].expected_points == 50
    assert result.constructors["blue"].expected_points == 26


def test_mathematically_decided_title_stays_certain():
    result = run({"ada": 100, "bo": 50}, [forecast(sprint=True)])

    assert result.drivers["ada"].p_title == 1
    assert result.drivers["bo"].p_title == 0


def test_certain_leader_collects_every_win():
    result = run({}, [forecast(scores=(3.0, 2.0, 1.0, 0.0))] * 3, temperature=0.001)

    assert result.drivers["ada"].expected_points == 30
    assert result.drivers["ada"].points_p10 == result.drivers["ada"].points_p90 == 30
    assert result.drivers["ada"].p_title == 1


def test_open_season_spreads_title_chances_and_aggregates_constructors():
    result = run({}, [forecast()] * 4)

    assert sum(o.p_title for o in result.drivers.values()) == pytest.approx(1)
    assert sum(o.p_top3 for o in result.drivers.values()) == pytest.approx(3)
    assert all(0.15 < o.p_title < 0.35 for o in result.drivers.values())
    for outlook in result.drivers.values():
        assert outlook.points_p10 < outlook.expected_points < outlook.points_p90
    red = result.drivers["ada"].expected_points + result.drivers["bo"].expected_points
    assert result.constructors["red"].expected_points == pytest.approx(red)


def test_sprint_rounds_add_sprint_points():
    plain = run({}, [forecast()])
    sprinting = run({}, [forecast(sprint=True)])

    assert sum(o.expected_points for o in plain.drivers.values()) == pytest.approx(22)
    assert sum(o.expected_points for o in sprinting.drivers.values()) == pytest.approx(28)


def test_retired_drivers_score_nothing():
    result = run({"ada": 5}, [forecast(p_dnf=(1.0, 0.0, 0.0, 0.0))])

    assert result.drivers["ada"].expected_points == 5


def test_ties_are_broken_by_simulated_wins():
    rounds = [forecast(scores=(3.0, 2.0, 1.0, 0.0))]

    result = run({"bo": 4}, rounds, temperature=0.001)

    assert result.drivers["ada"].expected_points == result.drivers["bo"].expected_points == 10
    assert result.drivers["ada"].p_title == 1


def test_constructor_points_can_be_given_directly():
    result = run({"ada": 1}, [], constructor_points={"blue": 99})

    assert result.constructors["blue"].p_title == 1


def test_no_drivers_gives_an_empty_forecast():
    result = simulate_championship((), {}, {}, [], SCHEME, 1.0, 10, np.random.default_rng(1))

    assert result.drivers == result.constructors == {}
