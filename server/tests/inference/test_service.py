import numpy as np
import pytest

from model.factories import history, quali, race, result
from predictor.inference.service import (
    PredictionService,
    Replay,
    provisional_grid,
    season_head_to_head,
)
from predictor.inference.store import ModelStore
from predictor.model.app_history import race_info
from predictor.model.features import RACE_PRE
from serving_world import (
    OPEN_ROUND,
    QUALIFIED_ROUND,
    SEASON,
    SIMULATIONS,
    add_season,
    exported_bundle,
    model_dir,
)

__all__ = ["exported_bundle", "model_dir"]


@pytest.fixture
def races(db):
    return add_season(db)


@pytest.fixture
def service(model_dir):
    return PredictionService(ModelStore(model_dir), SIMULATIONS)


def test_a_race_without_any_earlier_history_has_no_forecast(db, races, service):
    context = service.context(db)

    assert service.race(context, race(1990, 1)) is None
    assert service.qualifying(context, race(1990, 1)) is None
    assert service.teammates(context, race(1990, 1)) is None


def test_teammate_chances_of_both_drivers_add_up_to_one(db, races, service):
    context = service.context(db)
    target = race_info(races[QUALIFIED_ROUND])

    duels = service.teammates(context, target)

    for duel in duels:
        first, second = duel.drivers
        assert season_head_to_head(context.history, target, second, first) == duel.wins[::-1]
        assert 0 < duel.p_a_ahead < 1
        assert 0 < duel.quali_p_a_ahead < 1


def test_one_replay_reaches_the_same_features_as_a_fresh_one(db, races, service):
    context = service.context(db)
    shared = Replay(context)

    for number in (QUALIFIED_ROUND, OPEN_ROUND):
        target = race_info(races[number])
        state, teams = shared.before(target.key)
        fresh_state, fresh_teams = Replay(context).before(target.key)

        assert teams == fresh_teams
        np.testing.assert_array_equal(
            state.matrix(target, (), RACE_PRE).X, fresh_state.matrix(target, (), RACE_PRE).X
        )


def test_qualifying_order_is_the_grid_until_the_race_has_one():
    info = race(SEASON, 1)
    qualified = [quali(info, "ada", position=1), quali(info, "bo", position=2)]

    entries = provisional_grid(qualified)

    assert [(e.driver_id, e.grid, e.position) for e in entries if e.session == "race"] == [
        ("ada", 1, None),
        ("bo", 2, None),
    ]


def test_head_to_head_counts_only_shared_classified_races_before_the_target():
    first, second, third = (race(SEASON, number) for number in (1, 2, 3))
    past = history(
        (first, [result(first, "ada", position=1), result(first, "bo", position=2)]),
        (
            second,
            [
                result(second, "ada", position=8, status_class="dnf"),
                result(second, "bo", position=1),
            ],
        ),
        (third, [result(third, "bo", position=1), result(third, "ada", position=2)]),
    )

    assert season_head_to_head(past, third, "ada", "bo") == (1, 0)
