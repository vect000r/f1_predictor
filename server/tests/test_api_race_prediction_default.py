import datetime as dt

import pytest

from factories import make_constructor, make_driver, make_race, make_result
from predictor.api.deps import get_now
from predictor.season import latest_completed_race, next_race

SEASON = 2030
NOW = dt.datetime(2030, 6, 1, 12, 0, tzinfo=dt.UTC)
WEEK = dt.timedelta(days=7)
ORDER = ("driver_a", "driver_b", "driver_c")
HUGE_NUMBER = 99999999999999999999
NULL_FIELDS = ("season", "round", "race_name", "basis", "backtest")


@pytest.fixture(autouse=True)
def fixed_now(client):
    client.app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def grid(db):
    team = make_constructor(db)
    return team, {driver_id: make_driver(db, driver_id) for driver_id in ORDER}


def add_round(db, grid, round_number, completed=False, qualified=False, season=SEASON, **extra):
    team, drivers = grid
    race = make_race(db, season, round_number, starts_at=NOW + WEEK * (round_number - 3), **extra)
    for kind, wanted in (("race", completed), ("qualifying", qualified)):
        for position, driver_id in enumerate(ORDER if wanted else (), start=1):
            make_result(db, race, kind, drivers[driver_id], team, position)
    return race


def predict(client, **params):
    return client.get("/api/predictions/race", params=params)


def test_without_params_the_next_race_is_predicted_from_form(client, db, grid):
    add_round(db, grid, 1, completed=True)
    add_round(db, grid, 2, completed=True)
    add_round(db, grid, 3)
    add_round(db, grid, 4)

    body = predict(client).json()

    assert (body["season"], body["round"]) == (SEASON, 3)
    assert (body["state"], body["basis"]) == ("upcoming", "form")


def test_after_qualifying_the_default_target_uses_the_qualifying_basis(client, db, grid):
    add_round(db, grid, 1, completed=True)
    add_round(db, grid, 2, qualified=True)

    body = predict(client).json()

    assert (body["round"], body["state"], body["basis"]) == (2, "upcoming", "qualifying")


def test_in_the_off_season_the_latest_completed_race_is_shown(client, db, grid):
    add_round(db, grid, 1, completed=True)
    add_round(db, grid, 2, completed=True)
    add_round(db, grid, 3, cancelled=True)

    body = predict(client).json()

    assert (body["round"], body["state"]) == (2, "completed")
    assert {entry["actual_position"] for entry in body["entries"]} == {1, 2, 3}


def test_with_no_data_the_prediction_is_unavailable_with_null_fields(client):
    body = predict(client).json()

    assert (body["state"], body["unavailable_reason"]) == ("unavailable", "no_races")
    assert all(body[field] is None for field in NULL_FIELDS)
    assert body["entries"] == []


def test_a_season_alone_picks_the_target_inside_that_season(client, db, grid):
    add_round(db, grid, 1, completed=True, season=SEASON - 1)
    add_round(db, grid, 1, season=SEASON)

    assert predict(client, season=SEASON).json()["round"] == 1
    assert predict(client, season=SEASON + 5).status_code == 404


def test_out_of_range_season_is_rejected_not_a_server_error(client):
    assert predict(client, season=HUGE_NUMBER).status_code == 422


def test_next_race_skips_completed_and_cancelled_rounds(db, grid):
    add_round(db, grid, 1, completed=True)
    add_round(db, grid, 2, cancelled=True)
    third = add_round(db, grid, 3)

    assert next_race(db, SEASON).id == third.id
    assert next_race(db, SEASON + 1) is None


def test_latest_completed_race_spans_seasons_and_can_be_limited(db, grid):
    older = add_round(db, grid, 4, completed=True, season=SEASON - 1)
    newer = add_round(db, grid, 1, completed=True)

    assert latest_completed_race(db, SEASON - 1).id == newer.id
    assert latest_completed_race(db, SEASON - 1, SEASON - 1).id == older.id
    assert latest_completed_race(db, SEASON + 1) is None
