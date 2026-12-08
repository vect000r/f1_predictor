import pytest
from sqlalchemy import event

from factories import make_constructor, make_driver, make_driver_standing, make_race, make_season

SEASON = 2031
OTHER_SEASON = 2032
HISTORY_URL = "/api/seasons/{year}/standings/drivers/history"
DRIVER_KEYS = {"id", "code", "given_name", "family_name"}
OUT_OF_RANGE_YEAR = "99999999999999999999"


def get_history(client, year=SEASON):
    return client.get(HISTORY_URL.format(year=year))


def history_points(response):
    return {entry["driver"]["id"]: entry["points"] for entry in response.json()["drivers"]}


@pytest.fixture
def three_rounds(db):
    team = make_constructor(db, "team_a")
    for round_number, name in ((1, "First GP"), (2, "Second GP"), (3, "Third GP")):
        make_race(db, SEASON, round_number, name=name)
    ann, bob, cat = (
        make_driver(db, driver_id) for driver_id in ("ann_one", "bob_two", "cat_three")
    )
    make_driver_standing(db, SEASON, 1, ann, 1, 25, constructor=team)
    make_driver_standing(db, SEASON, 1, bob, 2, 18, constructor=team)
    make_driver_standing(db, SEASON, 2, ann, 2, 43, constructor=team)
    make_driver_standing(db, SEASON, 2, bob, 3, 36, constructor=team)
    make_driver_standing(db, SEASON, 2, cat, 1, 50, constructor=team)
    make_driver_standing(db, SEASON, 3, cat, 1, 75, constructor=team)
    make_driver_standing(db, SEASON, 3, ann, 2, 68, constructor=team)
    make_driver_standing(db, SEASON, 3, bob, 3, 61, constructor=team)


def test_history_lists_rounds_and_cumulative_points_in_order_of_latest_position(
    client, three_rounds
):
    body = get_history(client).json()

    assert set(body) == {"season", "rounds", "drivers"}
    assert body["season"] == SEASON
    assert body["rounds"] == [
        {"round": 1, "race_name": "First GP"},
        {"round": 2, "race_name": "Second GP"},
        {"round": 3, "race_name": "Third GP"},
    ]
    assert [entry["driver"]["id"] for entry in body["drivers"]] == [
        "cat_three",
        "ann_one",
        "bob_two",
    ]
    assert set(body["drivers"][0]) == {"driver", "points"}
    assert set(body["drivers"][0]["driver"]) == DRIVER_KEYS


def test_a_driver_who_joins_later_has_null_points_before_the_first_standing(client, three_rounds):
    points = history_points(get_history(client))

    assert points["cat_three"] == [None, 50.0, 75.0]
    assert points["ann_one"] == [25.0, 43.0, 68.0]


def test_a_driver_missing_from_the_latest_round_comes_last(client, db):
    ann, bob, cat = (
        make_driver(db, driver_id) for driver_id in ("ann_one", "bob_two", "cat_three")
    )
    make_driver_standing(db, SEASON, 1, ann, 1, 25)
    make_driver_standing(db, SEASON, 1, bob, 2, 18)
    make_driver_standing(db, SEASON, 2, cat, None, 5)
    make_driver_standing(db, SEASON, 2, bob, 1, 40)

    response = get_history(client)

    assert [entry["driver"]["id"] for entry in response.json()["drivers"]] == [
        "bob_two",
        "cat_three",
        "ann_one",
    ]
    assert history_points(response)["ann_one"] == [25.0, None]


def test_a_round_without_a_stored_race_has_a_null_name(client, db):
    make_driver_standing(db, SEASON, 1, make_driver(db, "ann_one"), 1, 25)

    assert get_history(client).json()["rounds"] == [{"round": 1, "race_name": None}]


def test_a_season_without_standings_returns_empty_lists(client, db):
    make_season(db, SEASON)

    assert get_history(client).json() == {"season": SEASON, "rounds": [], "drivers": []}


def test_other_seasons_are_not_mixed_in(client, db):
    make_driver_standing(db, SEASON, 1, make_driver(db, "ann_one"), 1, 25)
    make_driver_standing(db, OTHER_SEASON, 1, make_driver(db, "bob_two"), 1, 99)
    make_driver_standing(db, OTHER_SEASON, 2, make_driver(db, "cat_three"), 1, 99)

    body = get_history(client).json()

    assert [round_entry["round"] for round_entry in body["rounds"]] == [1]
    assert history_points(get_history(client)) == {"ann_one": [25.0]}


def test_an_unknown_season_is_not_found(client):
    assert get_history(client, year=SEASON + 50).status_code == 404


def test_an_out_of_range_season_is_rejected(client):
    assert get_history(client, year=OUT_OF_RANGE_YEAR).status_code == 422


def count_statements(db, action):
    statements = []

    def record(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    connection = db.get_bind()
    event.listen(connection, "before_cursor_execute", record)
    try:
        action()
    finally:
        event.remove(connection, "before_cursor_execute", record)
    return len(statements)


def test_the_number_of_queries_does_not_depend_on_drivers_or_rounds(client, db):
    def add_standings(count):
        for index in range(count):
            driver = make_driver(db, f"driver_{count}_{index}")
            for round_number in range(1, count + 1):
                make_driver_standing(db, SEASON, round_number, driver, index + 1, 10 * round_number)

    add_standings(2)
    few = count_statements(db, lambda: get_history(client))
    add_standings(6)
    many = count_statements(db, lambda: get_history(client))

    assert many == few
