import hashlib
import math

import numpy as np
import pytest

from model.factories import PARAMS, features, history, quali, race, result, sprint
from predictor.model.features import (
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    ROOKIE_FORM_PENALTY,
    build_all,
    build_matrix,
)
from predictor.model.records import History

SCHEMA_HASHES = {
    1: "f1ac5fa3f7b05c45776e2cb66bb4c786c86d45c5e06db12e33b562f3cc0cd42e",
    2: "cc4046b25901e02f907b667acaa27417cfc57109e03bdb5088c3d0d288695320",
}


def pair(info, alpha=1, bravo=2, **values):
    return [
        quali(info, "alpha", position=alpha, time=90_000 + 900 * (alpha - 1)),
        quali(info, "bravo", position=bravo, time=90_000 + 900 * (bravo - 1)),
        result(info, "alpha", position=alpha, **values),
        result(info, "bravo", position=bravo),
    ]


def season(rounds, year=2030, **values):
    infos = [race(year, number) for number in range(1, rounds + 1)]
    return [(info, pair(info, **values)) for info in infos]


def test_feature_names_match_the_schema_version():
    names = "\n".join(f"{mode}:{','.join(FEATURE_NAMES[mode])}" for mode in sorted(FEATURE_NAMES))

    assert hashlib.sha256(names.encode()).hexdigest() == SCHEMA_HASHES[FEATURE_SCHEMA_VERSION]


def test_modes_share_the_pre_qualifying_features():
    pre = FEATURE_NAMES["race_pre"]

    assert FEATURE_NAMES["quali"] == pre
    assert FEATURE_NAMES["race_post"][: len(pre)] == pre
    assert len(set(FEATURE_NAMES["race_post"])) == len(FEATURE_NAMES["race_post"])


def test_driver_form_weights_recent_races_more():
    first, second = race(2030, 1), race(2030, 2)
    past = history(
        (first, [quali(first, "alpha", position=4), result(first, "alpha", position=4, grid=6)]),
        (
            second,
            [
                quali(second, "alpha", position=1),
                quali(second, "bravo", "blue", position=2, time=89_100),
                result(second, "alpha", position=1, grid=1, points=25.0),
                sprint(second, "alpha", points=5.0),
            ],
        ),
    )

    values = features(past, race(2030, 3))["alpha"]

    assert values["form_finish"] == pytest.approx((4 * 0.5 + 1) / 1.5)
    assert values["form_positions_gained"] == pytest.approx((2 * 0.5 + 0) / 1.5)
    assert values["form_points"] == pytest.approx(30 / 1.5)
    assert values["form_quali_position"] == pytest.approx((4 * 0.5 + 1) / 1.5)
    assert values["form_quali_gap_pct"] == pytest.approx((900 / 89_100 * 100) / 1.5)


@pytest.mark.parametrize(
    ("status", "rate"), [("dnf", 1 / 1.5), ("lapped", 0.0), ("dns", 0.0), ("dsq", 0.0)]
)
def test_dnf_rate_counts_retirements_only(status, rate):
    first, second = race(2030, 1), race(2030, 2)
    past = history(
        (first, [result(first, "alpha")]),
        (second, [result(second, "alpha", status_class=status)]),
    )

    assert features(past, race(2030, 3))["alpha"]["form_dnf_rate"] == pytest.approx(rate)


def test_pit_lane_start_counts_as_the_back_of_the_grid_for_positions_gained():
    first = race(2030, 1)
    past = history((first, [result(first, "alpha", grid=0), result(first, "bravo")]))

    assert features(past, race(2030, 2))["alpha"]["form_positions_gained"] == 1


def test_missing_qualifying_times_stay_missing():
    first = race(2030, 1)
    past = history((first, [quali(first, "alpha", time=None), result(first, "alpha")]))
    target = race(2030, 2)

    values = features(past, target, "race_post", [quali(target, "alpha", time=None)])["alpha"]

    assert math.isnan(values["form_quali_gap_pct"])
    assert math.isnan(values["quali_gap_pct"])
    assert math.isnan(values["quali_teammate_gap_pct"])
    assert math.isnan(values["grid"])
    assert math.isnan(values["pit_lane_start"])


def test_races_without_qualifying_do_not_count_as_the_back_of_the_grid():
    first, second = race(2030, 1), race(2030, 2)
    past = history(
        (first, [quali(first, "alpha", position=3), result(first, "alpha")]),
        (second, [result(second, "alpha")]),
    )

    assert features(past, race(2030, 3))["alpha"]["form_quali_position"] == 3


def test_teammate_comparisons():
    past = history(*season(1), (race(2030, 2), pair(race(2030, 2), alpha=2, bravo=1)))
    third = race(2030, 3)
    past = history(
        *[(info, past.entries_for(info.key)) for info in past.races],
        (third, pair(third, status_class="dnf")),
    )

    values = features(past, race(2030, 4))

    slower = 900 / 90_000 * 100
    faster = -900 / 90_900 * 100
    expected = (faster * 0.25 + slower * 0.5 + faster) / 1.75
    assert values["alpha"]["teammate_quali_gap_pct"] == pytest.approx(expected)
    assert values["alpha"]["teammate_finish_share"] == 0.5
    assert values["alpha"]["teammate_quali_share"] == pytest.approx(2 / 3)
    assert values["bravo"]["teammate_quali_share"] == pytest.approx(1 / 3)


def test_teammate_follows_a_mid_season_driver_swap():
    first, second, target = race(2030, 1), race(2030, 2), race(2030, 3)
    past = history(
        (first, [quali(first, "alpha"), quali(first, "bravo", position=2, time=90_900)]),
        (second, [quali(second, "alpha", position=2, time=90_900), quali(second, "carl")]),
    )
    lineup = [
        quali(target, "alpha"),
        quali(target, "bravo", "blue", position=2, time=90_450),
        quali(target, "carl", position=3, time=91_800),
    ]

    values = features(past, target, "race_post", lineup)

    assert values["alpha"]["teammate_quali_share"] == 0.5
    assert values["alpha"]["quali_teammate_gap_pct"] == pytest.approx(-1800 / 91_800 * 100)
    assert math.isnan(values["bravo"]["quali_teammate_gap_pct"])
    assert values["bravo"]["team_starts"] == 0


def test_experience_flags():
    past = history(*season(5))
    target = race(2030, 6)
    lineup = [quali(target, "alpha"), quali(target, "bravo", "blue"), quali(target, "new")]

    values = features(past, target, entries=lineup)

    def experience(driver):
        names = ("career_starts", "team_starts", "is_rookie", "low_data")
        return [values[driver][name] for name in names]

    assert experience("alpha") == [5, 5, 0, 0]
    assert experience("bravo") == [5, 0, 0, 1]
    assert experience("new") == [0, 0, 1, 1]


def test_non_starts_do_not_count_as_experience():
    first = race(2030, 1)
    past = history((first, [result(first, "alpha", status_class="dns")]))

    assert features(past, race(2030, 2))["alpha"]["career_starts"] == 0


def test_team_features_describe_the_car():
    weekends = []
    for number, points in enumerate((0.0, 1.0, 2.0, 3.0, 4.0, 5.0), start=1):
        info = race(2030, number)
        status = "dnf" if number == 1 else "finished"
        entries = [
            quali(info, "alpha", time=90_900),
            quali(info, "fast", "blue", time=90_000),
            result(info, "alpha", points=points * 2, status_class=status),
            result(info, "fast", "blue"),
        ]
        weekends.append((info, entries))

    values = features(history(*weekends), race(2030, 7))["alpha"]

    assert values["team_quali_gap_pct"] == pytest.approx(1.0)
    assert values["team_points_trend"] == pytest.approx(2.0)
    assert values["team_dnf_rate"] == pytest.approx(1 / 6)


def test_team_features_reset_in_a_new_era():
    past = history(*season(3, year=2032))

    same_era = features(past, race(2032, 4))["alpha"]
    new_era = features(past, race(2033, 1))["alpha"]

    assert same_era["team_dnf_rate"] == 0
    for name in ("team_quali_gap_pct", "team_points_trend", "team_dnf_rate"):
        assert math.isnan(new_era[name])
    assert new_era["form_finish"] == same_era["form_finish"]


def test_circuit_features_use_all_history_at_the_circuit():
    old, other, recent = race(2030, 1), race(2030, 2, "street"), race(2033, 1)
    past = history(
        (old, [result(old, "alpha", position=3, grid=7), result(old, "bravo", position=1)]),
        (other, [result(other, "alpha", position=10, grid=1)]),
        (recent, [result(recent, "alpha", position=5, grid=3), result(recent, "bravo")]),
    )

    values = features(past, race(2033, 2))["alpha"]
    unknown = features(past, race(2033, 2, "new"))["alpha"]

    assert values["circuit_driver_finish"] == 4
    assert values["circuit_team_finish"] == pytest.approx((3 + 1 + 5 + 1) / 4)
    assert values["circuit_overtaking_difficulty"] == pytest.approx((4 + 0 + 2 + 0) / 4)
    for name in (
        "circuit_driver_finish",
        "circuit_team_finish",
        "circuit_overtaking_difficulty",
    ):
        assert math.isnan(unknown[name])


def test_championship_position_counts_race_and_sprint_points():
    first = race(2030, 1)
    past = history(
        (
            first,
            [
                result(first, "alpha", position=1, points=25.0),
                result(first, "bravo", position=2, points=18.0),
                sprint(first, "bravo", points=8.0),
            ],
        )
    )

    values = features(past, race(2030, 2))
    next_season = features(past, race(2031, 1))

    assert values["bravo"]["championship_position"] == 1
    assert values["alpha"]["championship_position"] == 2
    assert math.isnan(next_season["alpha"]["championship_position"])


def test_qualified_features_use_the_target_grid():
    target = race(2030, 2)
    entries = [
        quali(target, "alpha"),
        quali(target, "bravo", position=2, time=90_900),
        result(target, "alpha", grid=0),
        result(target, "bravo", grid=7),
    ]

    values = features(history(*season(1)), target, "race_post", entries)

    alpha, bravo = values["alpha"], values["bravo"]
    assert (alpha["quali_position"], alpha["quali_gap_pct"]) == (1, 0)
    assert (alpha["grid"], alpha["pit_lane_start"], alpha["grid_penalty_delta"]) == (2, 1, 1)
    assert (bravo["grid"], bravo["pit_lane_start"], bravo["grid_penalty_delta"]) == (7, 0, 5)
    assert bravo["quali_gap_pct"] == pytest.approx(1.0)


def test_rookies_are_filled_from_the_team_with_a_penalty():
    past = history(*season(2))
    target = race(2030, 3)

    values = features(past, target, entries=[quali(target, "new")])["new"]

    assert values["low_data"] == 1
    assert values["form_finish"] == 1.5 - ROOKIE_FORM_PENALTY["form_finish"]
    assert values["form_quali_position"] == 1.5 - ROOKIE_FORM_PENALTY["form_quali_position"]
    assert values["form_dnf_rate"] == pytest.approx(0.05)
    assert values["form_points"] == 0


def test_rookie_without_team_data_stays_missing():
    target = race(2030, 2)

    values = features(history(*season(1)), target, entries=[quali(target, "new", "green")])

    assert math.isnan(values["new"]["form_finish"])


def test_entry_list_comes_from_qualifying_then_the_latest_race():
    first, second = race(2030, 1), race(2030, 2)
    past = history(
        (first, [result(first, "zed"), result(first, "alpha")]),
        (second, [result(second, "carl"), result(second, "bravo")]),
    )
    target = race(2031, 1)

    assert list(features(past, target)) == ["bravo", "carl"]
    assert list(features(past, target, entries=[quali(target, "zed")])) == ["zed"]


def test_first_race_has_an_empty_matrix():
    matrix = build_matrix(History.of([race(2030, 1)], []), race(2030, 1), "race_pre", PARAMS)

    assert matrix.driver_ids == ()
    assert matrix.X.shape == (0, len(FEATURE_NAMES["race_pre"]))


@pytest.mark.parametrize("mode", sorted(FEATURE_NAMES))
def test_later_races_do_not_change_the_matrix(mode):
    past = history(*season(6))
    target = race(2030, 4)
    cut = History.of(
        [*past.before(target).races, target],
        [*past.before(target).entries, *past.entries_for(target.key)],
    )
    later = race(2030, 7)
    extreme = [
        quali(later, "alpha", "blue", position=99, time=500_000),
        result(later, "alpha", "blue", position=99, points=999.0, status_class="dnf"),
    ]
    extended = History.of([*past.races, later], [*past.entries, *extreme])

    expected = build_matrix(cut, target, mode, PARAMS)
    actual = build_matrix(extended, target, mode, PARAMS)

    assert actual.driver_ids == expected.driver_ids
    np.testing.assert_array_equal(actual.X, expected.X)
    assert actual.low_data == expected.low_data


def test_target_results_do_not_leak_before_the_race():
    target = race(2030, 3)
    entries = pair(target)
    changed = pair(target, status_class="dnf", points=999.0)

    first = features(history(*season(2)), target, entries=entries)
    second = features(history(*season(2)), target, entries=changed)

    assert str(first) == str(second)


@pytest.mark.parametrize("mode", sorted(FEATURE_NAMES))
def test_build_all_equals_building_each_race(mode):
    past = history(*season(6, year=2032), *season(3, year=2033))

    built = list(build_all(past, mode, PARAMS))

    assert [info for info, _ in built] == list(past.races)
    for info, matrix in built:
        single = build_matrix(past, info, mode, PARAMS)
        assert matrix.driver_ids == single.driver_ids
        assert matrix.low_data == single.low_data
        assert matrix.X.dtype == np.float64
        np.testing.assert_array_equal(matrix.X, single.X)
