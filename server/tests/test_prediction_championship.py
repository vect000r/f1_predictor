from dataclasses import replace

import pytest

from predictor.predictions.championship import (
    ProjectionEntry,
    RoundInfo,
    SeasonData,
    is_complete,
    project,
)


def round_info(number, completed=False, sprint=False, cancelled=False):
    return RoundInfo(number, sprint, completed, cancelled)


def single_round_season(standings):
    return SeasonData(2031, (round_info(1, completed=True),), {1: {}}, {}, {1: standings})


SEASON = SeasonData(
    season=2031,
    rounds=(
        round_info(1, completed=True),
        round_info(2, completed=True, sprint=True),
        round_info(3, sprint=True, cancelled=True),
        round_info(4, sprint=True),
        round_info(5),
    ),
    race_points={
        1: {"alpha": 25, "bravo": 18, "charlie": 15},
        2: {"alpha": 12, "bravo": 25, "charlie": 18},
    },
    sprint_points={2: {"alpha": 8, "bravo": 7, "charlie": 6}},
    standings_points={2: {"alpha": 45, "bravo": 50, "charlie": 39}},
)

EXPECTED_AFTER_ROUND_TWO = (
    ProjectionEntry("bravo", 1, 50, 100, 21.5),
    ProjectionEntry("alpha", 2, 45, 90, 18.5),
    ProjectionEntry("charlie", 3, 39, 78, 16.5),
)


def test_projection_adds_the_race_and_sprint_rates_for_the_remaining_rounds():
    projection = project(SEASON, 2)

    assert projection.after_round == 2
    assert projection.remaining_sprints == 1
    assert projection.entries == EXPECTED_AFTER_ROUND_TWO


def test_cancelled_rounds_are_not_remaining():
    reinstated = replace(
        SEASON, rounds=(*SEASON.rounds[:2], round_info(3, sprint=True), *SEASON.rounds[3:])
    )

    assert project(SEASON, 2).remaining_races == 2
    assert project(reinstated, 2).remaining_races == 3
    assert project(reinstated, 2).remaining_sprints == 2


def test_sprint_rate_is_zero_without_a_completed_sprint():
    rounds = (
        round_info(1, completed=True),
        round_info(2, completed=True),
        round_info(3, sprint=True),
    )

    projection = project(replace(SEASON, rounds=rounds), 2)

    assert projection.remaining_sprints == 1
    assert [entry.projected_points for entry in projection.entries] == [71.5, 63.5, 55.5]


def test_standings_fall_back_to_summed_race_and_sprint_points():
    without_standings = replace(SEASON, standings_points={1: {"alpha": 25}})

    assert project(without_standings, 2).entries == EXPECTED_AFTER_ROUND_TWO


def test_ties_break_on_current_points_then_driver_id():
    season = SeasonData(
        season=2031,
        rounds=(round_info(1, completed=True), round_info(2)),
        race_points={1: {"amy": 12, "zed": 8, "bob": 5, "cat": 5}},
        sprint_points={},
        standings_points={1: {"amy": 10, "zed": 14, "bob": 3, "cat": 3}},
    )

    order = [entry.driver_id for entry in project(season, 1).entries]

    assert order == ["zed", "amy", "bob", "cat"]


def test_ranking_uses_unrounded_points_and_output_is_rounded_to_one_decimal():
    entries = project(single_round_season({"amy": 10.01, "zed": 10.04}), 1).entries

    assert [entry.driver_id for entry in entries] == ["zed", "amy"]
    assert [entry.projected_points for entry in entries] == [10.0, 10.0]
    assert [entry.current_points for entry in entries] == [10.0, 10.0]


@pytest.mark.parametrize("after_round", [-1, 0, 3, 5])
def test_after_round_must_be_a_completed_round(after_round):
    with pytest.raises(ValueError):
        project(SEASON, after_round)


@pytest.mark.parametrize(
    ("rounds", "expected"),
    [
        ([round_info(1, completed=True), round_info(2, completed=True)], True),
        ([round_info(1, completed=True), round_info(2, cancelled=True)], True),
        ([round_info(1, completed=True), round_info(2)], False),
        ([round_info(1, cancelled=True)], False),
        ([], False),
    ],
)
def test_is_complete_ignores_cancelled_rounds(rounds, expected):
    assert is_complete(replace(SEASON, rounds=tuple(rounds))) is expected
