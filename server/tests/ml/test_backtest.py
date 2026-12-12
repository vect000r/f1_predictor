import pytest

from ml.synthetic import CONFIG, DRIVERS, SEASONS, seasons
from model.factories import PARAMS, race
from predictor.ml import backtest, params
from predictor.ml.labels import build_groups
from predictor.model.features import QUALI, RACE_POST, RACE_PRE
from predictor.model.records import History

TEST_SEASONS = (2032, 2033)


def run(step, past=None):
    return backtest.run_backtest(
        past or seasons(),
        PARAMS,
        form_window=3,
        test_seasons=1,
        step=step,
        config=CONFIG,
        simulations=200,
    )


def keys(groups):
    return {group.key for group in groups}


@pytest.mark.parametrize("step", backtest.STEPS)
def test_no_training_set_contains_the_test_race_or_later_ones(step, monkeypatch):
    seen = []
    original = backtest.split_for

    def spy(groups, target, chosen_step):
        split = original(groups, target, chosen_step)
        seen.append((target, split))
        return split

    monkeypatch.setattr(backtest, "split_for", spy)

    run(step)

    assert seen
    for target, split in seen:
        used = keys(split.fit) | keys(split.selection_train) | keys(split.selection_valid)
        assert max(used) < target.key
        assert {season for season, _ in keys(split.selection_valid)} == {target.season - 1}
        assert max(keys(split.selection_train)) < min(keys(split.selection_valid))
        if step == backtest.STEP_SEASON:
            assert max(keys(split.fit))[0] == target.season - 1


def test_race_step_trains_on_earlier_races_of_the_same_season():
    groups = list(build_groups(seasons(), RACE_PRE, PARAMS))
    target = next(group for group in groups if group.key == (2033, 4))

    split = backtest.split_for(groups, target, backtest.STEP_RACE)

    assert max(keys(split.fit)) == (2033, 3)


def test_every_test_race_is_scored_for_all_predictors():
    result = run(backtest.STEP_SEASON)

    assert result.test_seasons == TEST_SEASONS
    expected = {*params.OBJECTIVES, "form", "plackett_luce"}
    for mode in (RACE_PRE, RACE_POST, QUALI):
        scored = result.races[mode]
        assert len(scored) == 12
        wanted = expected | ({"qualifying"} if mode == RACE_POST else set())
        assert all(set(race.contenders) == wanted for race in scored)
    assert len(result.validations) == 3 * len(TEST_SEASONS) * len(params.OBJECTIVES)


def test_results_are_deterministic():
    assert run(backtest.STEP_SEASON) == run(backtest.STEP_SEASON)


def test_later_races_do_not_change_earlier_scores():
    shorter = run(backtest.STEP_RACE, seasons(SEASONS[:3]))
    longer = run(backtest.STEP_RACE)

    for mode, scored in longer.races.items():
        assert [race for race in scored if race.season == 2032] == [
            race for race in shorter.races[mode] if race.season == 2032
        ]


def test_ndcg_is_one_for_the_ideal_order_and_lower_when_reversed():
    gains = {name: float(len(DRIVERS) - index) for index, name in enumerate(DRIVERS)}

    assert backtest.ndcg_at(DRIVERS, gains, 3) == pytest.approx(1.0)
    assert backtest.ndcg_at(DRIVERS[::-1], gains, 3) < 0.5
    assert backtest.ndcg_at(DRIVERS, dict.fromkeys(DRIVERS, 0.0), 3) == 0.0


def test_championship_is_checked_after_every_round_but_the_last():
    result = run(backtest.STEP_SEASON)

    assert [(c.season, c.after_round) for c in result.checkpoints] == [
        (season, number) for season in TEST_SEASONS for number in range(1, 6)
    ]
    assert all(0 <= c.model_brier <= 2 for c in result.checkpoints)


def test_unfinished_season_has_no_championship_checkpoints():
    past = seasons()
    unraced = race(2033, 7)

    result = run(backtest.STEP_SEASON, History.of([*past.races, unraced], past.entries))

    assert {c.season for c in result.checkpoints} == {2032}


def test_later_races_do_not_change_earlier_probabilities():
    shorter = run(backtest.STEP_RACE, seasons(SEASONS[:3]))
    longer = run(backtest.STEP_RACE)

    for mode, observations in shorter.probabilities.items():
        assert [o for o in longer.probabilities[mode] if o.season == 2032] == observations
    assert [c for c in longer.checkpoints if c.season == 2032] == shorter.checkpoints
