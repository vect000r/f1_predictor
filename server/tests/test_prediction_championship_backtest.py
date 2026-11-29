from dataclasses import replace

import pytest

from predictor.predictions.championship import (
    ChampionshipBacktest,
    RoundInfo,
    SeasonData,
    backtest,
    final_order,
    project,
    remaining_rounds_using_final_calendar,
)


def round_info(number, completed=True, cancelled=False):
    return RoundInfo(number, False, completed, cancelled)


def cancelled_third_round_season(third_round):
    return SeasonData(
        season=2031,
        rounds=(round_info(1), round_info(2), third_round, round_info(4)),
        race_points={
            1: {"alpha": 25, "bravo": 18},
            2: {"alpha": 12, "bravo": 25},
            4: {"alpha": 18, "bravo": 15},
        },
        sprint_points={},
        standings_points={
            1: {"alpha": 25, "bravo": 18},
            2: {"alpha": 37, "bravo": 43},
            4: {"alpha": 55, "bravo": 58},
        },
    )


FOUR_ROUNDS = SeasonData(
    season=2031,
    rounds=tuple(round_info(number) for number in range(1, 5)),
    race_points={
        1: {"alpha": 25, "bravo": 18, "charlie": 15},
        2: {"alpha": 12, "bravo": 25, "charlie": 18},
        3: {"alpha": 25, "bravo": 12, "charlie": 18},
        4: {"alpha": 10, "bravo": 25, "charlie": 18},
    },
    sprint_points={},
    standings_points={
        1: {"alpha": 25, "bravo": 18, "charlie": 15},
        2: {"alpha": 37, "bravo": 43, "charlie": 33},
        3: {"alpha": 62, "bravo": 55, "charlie": 51},
        4: {"alpha": 72, "bravo": 80, "charlie": 69},
    },
)


def truncated_after(season, after_round):
    def keep(table):
        return {number: points for number, points in table.items() if number <= after_round}

    return replace(
        season,
        rounds=tuple(
            replace(info, completed=info.completed and info.round <= after_round)
            for info in season.rounds
        ),
        race_points=keep(season.race_points),
        sprint_points=keep(season.sprint_points),
        standings_points=keep(season.standings_points),
    )


def test_metrics_on_a_four_round_season_are_hand_computed():
    result = backtest([FOUR_ROUNDS])

    assert result == ChampionshipBacktest(
        checkpoints=3,
        mean_abs_points_error=8.259,
        mean_abs_position_error=0.444,
        champion_hit_rate=0.333,
    )


def test_points_error_uses_unrounded_projected_points():
    assert project(FOUR_ROUNDS, 3).entries[0].projected_points == 82.7
    assert backtest([FOUR_ROUNDS]).mean_abs_points_error != 8.267


@pytest.mark.parametrize("after_round", [1, 2, 3])
def test_a_checkpoint_does_not_use_later_rounds(after_round):
    assert project(truncated_after(FOUR_ROUNDS, after_round), after_round) == project(
        FOUR_ROUNDS, after_round
    )


def test_no_complete_season_gives_none():
    unfinished = replace(FOUR_ROUNDS, rounds=(*FOUR_ROUNDS.rounds[:3], round_info(4, False)))

    assert backtest([]) is None
    assert backtest([unfinished]) is None


def test_a_season_with_a_missing_round_before_the_last_completed_one_is_ignored():
    gap = replace(
        FOUR_ROUNDS, rounds=(FOUR_ROUNDS.rounds[0], round_info(2, False), *FOUR_ROUNDS.rounds[2:])
    )

    assert backtest([gap]) is None
    assert backtest([gap, FOUR_ROUNDS]) == backtest([FOUR_ROUNDS])


def test_a_single_round_season_has_no_checkpoints():
    single = SeasonData(2031, (round_info(1),), {1: {"alpha": 25}}, {}, {1: {"alpha": 25}})

    assert backtest([single]) is None


def test_cancelled_rounds_are_not_counted_as_remaining():
    season = SeasonData(
        season=2031,
        rounds=(round_info(1), round_info(2), round_info(3, False, True)),
        race_points={1: {"alpha": 25, "bravo": 18}, 2: {"alpha": 18, "bravo": 25}},
        sprint_points={},
        standings_points={1: {"alpha": 25, "bravo": 18}, 2: {"alpha": 43, "bravo": 43}},
    )

    assert backtest([season]) == ChampionshipBacktest(1, 7.0, 0.0, 1.0)


def test_a_driver_who_joins_late_is_ranked_in_the_final_order_but_not_projected():
    season = SeasonData(
        season=2031,
        rounds=(round_info(1), round_info(2)),
        race_points={1: {"alpha": 25, "bravo": 18}, 2: {"alpha": 18, "bravo": 15, "late": 50}},
        sprint_points={},
        standings_points={
            1: {"alpha": 25, "bravo": 18},
            2: {"alpha": 43, "bravo": 33, "late": 50},
        },
    )

    assert backtest([season]) == ChampionshipBacktest(1, 5.0, 1.0, 0.0)


def test_metrics_are_pooled_across_complete_seasons():
    later = replace(FOUR_ROUNDS, season=2032)

    assert backtest([FOUR_ROUNDS, later]) == replace(backtest([FOUR_ROUNDS]), checkpoints=6)


def test_a_cancelled_round_is_not_a_checkpoint():
    season = cancelled_third_round_season(round_info(3, False, True))

    assert backtest([season]) == ChampionshipBacktest(2, 7.75, 0.5, 0.5)


def test_checkpoint_uses_final_calendar_cancellations():
    cancelled = cancelled_third_round_season(round_info(3, False, True))
    reinstated = cancelled_third_round_season(round_info(3, False, False))

    assert [info.round for info in remaining_rounds_using_final_calendar(cancelled, 1)] == [2, 4]
    assert project(cancelled, 1).remaining_races == 2
    assert project(reinstated, 1).remaining_races == 3


def test_exact_ties_in_final_points_rank_by_driver_id():
    season = SeasonData(
        season=2031,
        rounds=(round_info(1), round_info(2)),
        race_points={1: {"alpha": 18, "bravo": 25}, 2: {"alpha": 25, "bravo": 18}},
        sprint_points={},
        standings_points={1: {"alpha": 18, "bravo": 25}, 2: {"alpha": 43, "bravo": 43}},
    )

    assert final_order({"bravo": 43, "alpha": 43}) == ["alpha", "bravo"]
    assert backtest([season]) == ChampionshipBacktest(1, 7.0, 1.0, 0.0)
