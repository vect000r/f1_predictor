import datetime as dt

import pytest
from sqlalchemy import event

from factories import make_constructor, make_driver, make_race, make_result
from predictor.api.deps import get_now

SEASON = 2030
NOW = dt.datetime(2031, 1, 15, 12, 0, tzinfo=dt.UTC)
WEEK = dt.timedelta(days=7)
HUGE_NUMBER = 99999999999999999999
MAX_STATEMENTS = 8
KEYS = {
    "season",
    "state",
    "unavailable_reason",
    "after_round",
    "remaining_races",
    "remaining_sprints",
    "entries",
    "backtest",
    "basis",
    "constructors",
}
ENTRY_KEYS = {
    "projected_position",
    "driver",
    "current_points",
    "projected_points",
    "points_per_race",
    "p_title",
    "p_top3",
    "expected_points",
    "points_p10",
    "points_p90",
}
BACKTEST_KEYS = {
    "checkpoints",
    "mean_abs_points_error",
    "mean_abs_position_error",
    "champion_hit_rate",
}


@pytest.fixture(autouse=True)
def fixed_now(client):
    client.app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def grid(db):
    return make_constructor(db), (make_driver(db, "driver_a"), make_driver(db, "driver_b"))


def add_round(db, grid, round_number, completed=True, season=SEASON, **extra):
    team, drivers = grid
    race = make_race(db, season, round_number, starts_at=NOW + WEEK * round_number, **extra)
    for driver, position, points in zip(drivers, (1, 2), (25, 18), strict=True):
        if completed:
            make_result(db, race, "race", driver, team, position, points=points)
    return race


def projection(client, **params):
    response = client.get("/api/predictions/championship", params=params)
    assert response.status_code == 200
    return response.json()


def test_a_mid_season_projection_is_hand_checked_for_two_drivers(client, db, grid):
    add_round(db, grid, 1)
    add_round(db, grid, 2)
    add_round(db, grid, 3, completed=False)
    add_round(db, grid, 4, completed=False)

    body = projection(client, season=SEASON)

    assert set(body) == KEYS
    assert (body["state"], body["after_round"], body["remaining_races"]) == ("projected", 2, 2)
    assert body["remaining_sprints"] == 0
    first, second = body["entries"]
    assert set(first) == ENTRY_KEYS
    assert (first["driver"]["id"], first["current_points"], first["projected_points"]) == (
        "driver_a",
        50,
        100,
    )
    assert (second["driver"]["id"], second["current_points"], second["projected_points"]) == (
        "driver_b",
        36,
        72,
    )
    assert (first["points_per_race"], second["projected_position"]) == (25, 2)


def test_a_complete_season_is_final_with_the_final_points(client, db, grid):
    add_round(db, grid, 1)
    add_round(db, grid, 2)
    add_round(db, grid, 3, cancelled=True, completed=False)

    body = projection(client, season=SEASON)

    assert (body["state"], body["after_round"], body["remaining_races"]) == ("final", 2, 0)
    assert [(e["current_points"], e["projected_points"]) for e in body["entries"]] == [
        (50, 50),
        (36, 36),
    ]


def test_a_gap_before_the_last_completed_round_is_not_dropped(client, db, grid):
    add_round(db, grid, 1)
    add_round(db, grid, 2)
    gap = add_round(db, grid, 3, completed=False)
    add_round(db, grid, 4)

    body = projection(client, season=SEASON)

    assert (body["state"], body["after_round"], body["remaining_races"]) == ("projected", 2, 2)
    team, drivers = grid
    make_result(db, gap, "race", drivers[0], team, 1, points=25)
    db.expire_all()
    assert projection(client, season=SEASON)["after_round"] == 4


def test_a_gap_at_the_first_round_gives_no_completed_rounds(client, db, grid):
    add_round(db, grid, 1, completed=False)
    add_round(db, grid, 2)

    body = projection(client, season=SEASON)

    assert (body["state"], body["unavailable_reason"]) == ("unavailable", "no_completed_rounds")


def test_the_pre_season_of_a_new_season_has_no_completed_rounds(client, db, grid):
    add_round(db, grid, 1, completed=False)

    body = projection(client, season=SEASON)

    assert set(body) == KEYS
    assert (body["season"], body["state"], body["entries"]) == (SEASON, "unavailable", [])
    assert (body["unavailable_reason"], body["after_round"], body["backtest"]) == (
        "no_completed_rounds",
        None,
        None,
    )


def test_an_empty_database_has_no_data_and_a_null_season(client):
    body = projection(client)

    assert set(body) == KEYS
    assert (body["season"], body["state"], body["unavailable_reason"]) == (
        None,
        "unavailable",
        "no_data",
    )


def test_the_default_season_is_the_one_with_standings(client, db, grid):
    add_round(db, grid, 1)
    add_round(db, grid, 1, completed=False, season=SEASON + 1)

    body = projection(client)

    assert (body["season"], body["state"]) == (SEASON, "final")


def test_unknown_and_out_of_range_seasons_are_rejected(client, db, grid):
    add_round(db, grid, 1)

    assert (
        client.get("/api/predictions/championship", params={"season": SEASON + 9}).status_code
        == 404
    )
    assert (
        client.get("/api/predictions/championship", params={"season": HUGE_NUMBER}).status_code
        == 422
    )


def test_the_backtest_uses_complete_seasons(client, db, grid):
    for round_number in (1, 2, 3):
        add_round(db, grid, round_number, season=SEASON - 1)
    add_round(db, grid, 1)
    add_round(db, grid, 2, completed=False)

    body = projection(client, season=SEASON)

    assert body["state"] == "projected"
    assert set(body["backtest"]) == BACKTEST_KEYS
    assert body["backtest"]["checkpoints"] == 2
    assert body["backtest"]["champion_hit_rate"] == 1.0


def test_the_endpoint_uses_a_bounded_number_of_statements(client, db, grid):
    add_round(db, grid, 1)
    add_round(db, grid, 2, completed=False)
    db.expire_all()
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(db.get_bind(), "before_cursor_execute", record)
    try:
        assert projection(client)["state"] == "projected"
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", record)

    assert 0 < len(statements) <= MAX_STATEMENTS
