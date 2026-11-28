from dataclasses import replace

import pytest

from predictor.predictions.race import Basis, RaceRecord, backtest, predict_race, spearman


def finishing(*driver_ids):
    return {driver_id: position for position, driver_id in enumerate(driver_ids, start=1)}


def make_race(round_number, finishing_order=(), qualifying_order=(), season=2026):
    return RaceRecord(
        season=season,
        round=round_number,
        finishing=finishing(*finishing_order),
        qualifying=finishing(*qualifying_order),
    )


def test_qualifying_basis_follows_qualifying_order():
    history = [make_race(1, ["a", "b", "c", "x"])]
    target = make_race(2, qualifying_order=["c", "a", "b"])

    prediction = predict_race(target, history, {}, form_window=5)

    assert prediction.basis is Basis.QUALIFYING
    assert prediction.order == ("c", "a", "b")


def test_form_basis_uses_mean_over_the_window():
    history = [make_race(1, "abc"), make_race(2, "bca"), make_race(3, "cab")]
    target = make_race(4)

    full = predict_race(target, history, {}, form_window=3)
    recent = predict_race(target, history, {}, form_window=1)

    assert full.basis is Basis.FORM
    assert full.order == ("a", "b", "c")
    assert recent.order == ("c", "a", "b")


def test_form_ties_break_by_prior_position_then_driver_id():
    history = [make_race(1, "abc"), make_race(2, "bac")]
    target = make_race(3)

    by_prior = predict_race(target, history, {"b": 1, "a": 2}, form_window=5)
    missing_prior_is_last = predict_race(target, history, {"b": 9}, form_window=5)
    by_id = predict_race(target, history, {}, form_window=5)

    assert by_prior.order == ("b", "a", "c")
    assert missing_prior_is_last.order == ("b", "a", "c")
    assert by_id.order == ("a", "b", "c")


def test_driver_without_a_score_goes_last():
    history = [
        make_race(1, "ab"),
        replace(make_race(2, "ab"), finishing={"a": 1, "b": 2, "n": None}),
    ]

    prediction = predict_race(make_race(3), history, {}, form_window=5)

    assert prediction.order == ("a", "b", "n")


def test_entry_list_falls_back_to_the_latest_completed_race():
    history = [make_race(1, "abc"), make_race(2, "ab"), make_race(3)]

    prediction = predict_race(make_race(4), history, {}, form_window=5)

    assert set(prediction.order) == {"a", "b"}


def test_no_data_gives_no_prediction():
    assert predict_race(make_race(1), [], {}, form_window=5) is None
    assert predict_race(make_race(2), [make_race(1)], {}, form_window=5) is None


def test_invalid_window_is_rejected():
    with pytest.raises(ValueError):
        predict_race(make_race(2), [make_race(1, "ab")], {}, form_window=0)


def test_future_races_do_not_change_an_earlier_prediction():
    target = make_race(2)
    past = make_race(1, "abc")
    future = make_race(3, "abc")
    changed_future = make_race(3, "cba")

    first = predict_race(target, [past, future], {}, form_window=5)
    second = predict_race(target, [past, changed_future], {}, form_window=5)

    assert first == second
    assert first.order == ("a", "b", "c")


def test_spearman_extremes_and_short_input():
    actual = finishing("a", "b", "c")

    assert spearman(["a", "b", "c"], actual) == 1.0
    assert spearman(["c", "b", "a"], actual) == -1.0
    assert spearman(["a"], actual) is None
    assert spearman(["a", "z"], actual) is None


def test_spearman_re_ranks_shared_drivers():
    assert spearman(["z", "a", "b"], {"a": 5, "b": 9}) == 1.0


def three_race_season():
    return [
        make_race(1, "abcd"),
        make_race(2, "badc"),
        make_race(3, "acbd"),
    ]


def test_form_backtest_matches_hand_computed_metrics():
    prior = {(2026, 3): {"a": 1, "b": 2, "c": 3, "d": 4}}

    result = backtest(three_race_season(), Basis.FORM, 5, prior)

    assert result.races == 2
    assert result.mean_abs_position_error == 0.75
    assert result.spearman_mean == 0.7
    assert result.winner_hit_rate == 0.5
    assert result.podium_overlap == 0.833


def test_qualifying_backtest_uses_own_qualifying_and_skips_races_without_it():
    history = [
        make_race(1, "abc"),
        make_race(2, "abc", qualifying_order="acb"),
        make_race(3, "abc"),
    ]

    result = backtest(history, Basis.QUALIFYING, 5, {})

    assert result.races == 1
    assert result.mean_abs_position_error == 0.667
    assert result.spearman_mean == 0.5
    assert result.winner_hit_rate == 1.0
    assert result.podium_overlap == 1.0


def test_backtest_skips_null_actual_positions():
    unclassified = {"a": 1, "b": 2, "c": None}
    history = [
        RaceRecord(2026, 1, {"a": 1, "b": 2, "c": 3}, {}),
        RaceRecord(2026, 2, unclassified, {}),
    ]

    result = backtest(history, Basis.FORM, 5, {})

    assert result.races == 1
    assert result.mean_abs_position_error == 0.0


def test_backtest_ignores_incomplete_races():
    history = [make_race(1, "ab"), make_race(2), make_race(3, "ba")]

    result = backtest(history, Basis.FORM, 5, {})

    assert result.races == 1


def test_backtest_needs_more_than_one_completed_race():
    assert backtest([make_race(1, "abc")], Basis.FORM, 5, {}) is None
    assert backtest([make_race(1, "abc"), make_race(2)], Basis.FORM, 5, {}) is None
    assert backtest([], Basis.QUALIFYING, 5, {}) is None
