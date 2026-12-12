import datetime as dt

import pytest
from sqlalchemy import event

from factories import make_constructor, make_driver, make_race, make_result
from predictor.api.deps import get_now

SEASON = 2030
NOW = dt.datetime(2030, 6, 1, 12, 0, tzinfo=dt.UTC)
WEEK = dt.timedelta(days=7)
DRIVERS = ("driver_a", "driver_b", "driver_c")
HUGE_NUMBER = 99999999999999999999
MAX_STATEMENTS = 8
PREDICTION_KEYS = {
    "season",
    "round",
    "race_name",
    "state",
    "unavailable_reason",
    "basis",
    "entries",
    "backtest",
    "model",
    "calibration",
    "in_sample",
}
ENTRY_KEYS = {
    "predicted_position",
    "driver",
    "constructor",
    "actual_position",
    "p_win",
    "p_podium",
    "p_points",
    "p_dnf",
    "expected_position",
    "low_data",
}
BACKTEST_KEYS = {
    "races",
    "mean_abs_position_error",
    "spearman_mean",
    "winner_hit_rate",
    "podium_overlap",
}


@pytest.fixture(autouse=True)
def fixed_now(client):
    client.app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def grid(db):
    team = make_constructor(db)
    return team, {driver_id: make_driver(db, driver_id) for driver_id in DRIVERS}


def add_round(db, grid, round_number, race_order=None, qualifying_order=None):
    team, drivers = grid
    race = make_race(db, SEASON, round_number, starts_at=NOW + WEEK * (round_number - 5))
    for kind, order in (("race", race_order), ("qualifying", qualifying_order)):
        for position, driver_id in enumerate(order or (), start=1):
            make_result(db, race, kind, drivers[driver_id], team, position)
    return race


def predict(client, **params):
    return client.get("/api/predictions/race", params=params)


def test_an_upcoming_race_is_predicted_from_form_before_qualifying(client, db, grid):
    add_round(db, grid, 1, race_order=("driver_b", "driver_a", "driver_c"))
    add_round(db, grid, 2)

    body = predict(client, season=SEASON, round=2).json()

    assert set(body) == PREDICTION_KEYS
    assert (body["state"], body["basis"], body["round"]) == ("upcoming", "form", 2)
    assert [entry["driver"]["id"] for entry in body["entries"]] == [
        "driver_b",
        "driver_a",
        "driver_c",
    ]
    assert set(body["entries"][0]) == ENTRY_KEYS
    assert body["entries"][0]["actual_position"] is None
    assert body["entries"][0]["constructor"]["id"] == "team_a"


def test_qualifying_changes_the_basis_and_the_order(client, db, grid):
    add_round(db, grid, 1, race_order=("driver_b", "driver_a", "driver_c"))
    add_round(db, grid, 2, qualifying_order=("driver_c", "driver_b", "driver_a"))

    body = predict(client, season=SEASON, round=2).json()

    assert body["basis"] == "qualifying"
    assert [entry["driver"]["id"] for entry in body["entries"]] == [
        "driver_c",
        "driver_b",
        "driver_a",
    ]


def test_a_completed_race_carries_the_actual_positions(client, db, grid):
    add_round(db, grid, 1, race_order=("driver_b", "driver_a", "driver_c"))
    add_round(db, grid, 2, race_order=("driver_c", "driver_a", "driver_b"))

    body = predict(client, season=SEASON, round=2).json()

    actual = {entry["driver"]["id"]: entry["actual_position"] for entry in body["entries"]}
    assert body["state"] == "completed"
    assert actual == {"driver_c": 1, "driver_a": 2, "driver_b": 3}


def test_a_race_without_an_entry_list_is_insufficient_data(client, db, grid):
    add_round(db, grid, 1)

    body = predict(client, season=SEASON, round=1).json()

    assert (body["state"], body["unavailable_reason"]) == ("unavailable", "insufficient_data")
    assert (body["basis"], body["entries"], body["backtest"]) == (None, [], None)
    assert body["race_name"] == "Round 1 Grand Prix"


def test_an_unknown_round_or_season_is_not_found(client, db, grid):
    add_round(db, grid, 1)

    assert predict(client, season=SEASON, round=9).status_code == 404
    assert predict(client, season=SEASON + 1, round=1).status_code == 404


def test_a_cancelled_race_is_not_found(client, db, grid):
    make_race(db, SEASON, 1, starts_at=NOW + WEEK, cancelled=True)

    assert predict(client, season=SEASON, round=1).status_code == 404


def test_a_round_without_a_season_is_rejected(client):
    assert predict(client, round=1).status_code == 422


def test_out_of_range_values_are_rejected_not_a_server_error(client):
    assert predict(client, season=HUGE_NUMBER, round=1).status_code == 422
    assert predict(client, season=SEASON, round=HUGE_NUMBER).status_code == 422


def test_the_backtest_appears_once_two_races_are_completed(client, db, grid):
    order = ("driver_a", "driver_b", "driver_c")
    add_round(db, grid, 1, race_order=order)
    add_round(db, grid, 3)
    before = predict(client, season=SEASON, round=3).json()
    add_round(db, grid, 2, race_order=order)

    body = predict(client, season=SEASON, round=3).json()

    assert before["backtest"] is None
    assert set(body["backtest"]) == BACKTEST_KEYS
    assert body["backtest"]["races"] == 1
    assert body["backtest"]["winner_hit_rate"] == 1.0


def test_spearman_is_null_when_no_race_has_two_comparable_drivers(client, db, grid):
    team, drivers = grid
    first = add_round(db, grid, 1)
    make_result(db, first, "race", drivers["driver_a"], team, 1)
    second = add_round(db, grid, 2)
    make_result(db, second, "race", drivers["driver_a"], team, 1)
    add_round(db, grid, 3)

    body = predict(client, season=SEASON, round=3).json()

    assert body["backtest"]["races"] == 1
    assert body["backtest"]["spearman_mean"] is None


def test_the_endpoint_uses_a_bounded_number_of_statements(client, db, grid):
    order = ("driver_a", "driver_b", "driver_c")
    add_round(db, grid, 1, race_order=order)
    add_round(db, grid, 2, race_order=order)
    add_round(db, grid, 3, qualifying_order=order)
    db.expire_all()
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(db.get_bind(), "before_cursor_execute", record)
    try:
        assert predict(client, season=SEASON, round=3).status_code == 200
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", record)

    assert 0 < len(statements) <= MAX_STATEMENTS
