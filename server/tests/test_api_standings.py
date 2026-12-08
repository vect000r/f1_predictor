import pytest
from sqlalchemy import event

from factories import (
    make_constructor,
    make_constructor_standing,
    make_driver,
    make_driver_standing,
    make_season,
)
from predictor.settings import Settings

SEASON = 2031
OTHER_SEASON = 2032
DRIVERS_URL = "/api/seasons/{year}/standings/drivers"
ROW_KEYS = {"position", "driver", "constructor", "points", "wins"}
DRIVER_KEYS = {"id", "code", "given_name", "family_name"}
CONSTRUCTOR_KEYS = {"id", "name"}


def get_standings(client, year=SEASON, **params):
    return client.get(DRIVERS_URL.format(year=year), params=params)


def driver_ids(response):
    return [row["driver"]["id"] for row in response.json()["standings"]]


@pytest.fixture
def team(db):
    return make_constructor(db, "team_a")


@pytest.fixture
def two_rounds(db, team):
    first, second = make_driver(db, "ann_one"), make_driver(db, "bob_two")
    make_driver_standing(db, SEASON, 1, first, 1, 25, wins=1, constructor=team)
    make_driver_standing(db, SEASON, 1, second, 2, 18, constructor=team)
    make_driver_standing(db, SEASON, 2, second, 1, 43, wins=1, constructor=team)
    make_driver_standing(db, SEASON, 2, first, 2, 37, wins=1, constructor=team)


def test_without_a_round_the_latest_round_with_standings_is_returned(client, two_rounds):
    response = get_standings(client)

    assert response.status_code == 200
    body = response.json()
    assert (body["season"], body["round"]) == (SEASON, 2)
    assert [(row["driver"]["id"], row["position"], row["points"]) for row in body["standings"]] == [
        ("bob_two", 1, 43.0),
        ("ann_one", 2, 37.0),
    ]


def test_an_explicit_round_returns_that_round(client, two_rounds):
    body = get_standings(client, round=1).json()

    assert body["round"] == 1
    assert [(row["driver"]["id"], row["wins"]) for row in body["standings"]] == [
        ("ann_one", 1),
        ("bob_two", 0),
    ]


def test_every_field_is_present_including_null_ones(client, db, team):
    make_driver_standing(db, SEASON, 1, make_driver(db, "ann_one"), 1, 25, constructor=team)
    make_driver_standing(db, SEASON, 1, make_driver(db, "bob_two"), None, 0)

    body = get_standings(client).json()

    assert set(body) == {"season", "round", "standings"}
    with_team, without_team = body["standings"]
    assert set(with_team) == ROW_KEYS
    assert set(with_team["driver"]) == DRIVER_KEYS
    assert set(with_team["constructor"]) == CONSTRUCTOR_KEYS
    assert with_team["driver"]["code"] is None
    assert set(without_team) == ROW_KEYS
    assert without_team["constructor"] is None
    assert without_team["position"] is None


def test_a_round_without_standings_is_not_found(client, two_rounds):
    response = get_standings(client, round=3)

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_a_season_without_standings_returns_a_null_round(client, db):
    make_season(db, SEASON)

    response = get_standings(client)

    assert response.status_code == 200
    assert response.json() == {"season": SEASON, "round": None, "standings": []}


def test_an_explicit_round_in_a_season_without_standings_is_not_found(client, db):
    make_season(db, SEASON)

    assert get_standings(client, round=1).status_code == 404


def test_missing_positions_come_last_and_ties_are_ordered_by_points_then_id(client, db):
    rows = [
        ("zed_null_low", None, 5),
        ("amy_null_low", None, 5),
        ("cat_null_high", None, 9),
        ("dan_second_low", 2, 30),
        ("eve_second_high", 2, 40),
        ("fay_first", 1, 50),
    ]
    for driver_id, position, points in rows:
        make_driver_standing(db, SEASON, 1, make_driver(db, driver_id), position, points)

    assert driver_ids(get_standings(client)) == [
        "fay_first",
        "eve_second_high",
        "dan_second_low",
        "cat_null_high",
        "amy_null_low",
        "zed_null_low",
    ]


def test_standings_of_other_seasons_are_not_mixed_in(client, db, team):
    driver, other = make_driver(db, "ann_one"), make_driver(db, "bob_two")
    make_driver_standing(db, SEASON, 1, driver, 1, 25, constructor=team)
    make_driver_standing(db, OTHER_SEASON, 1, other, 1, 77, constructor=team)
    make_driver_standing(db, OTHER_SEASON, 7, other, 1, 99, constructor=team)

    body = get_standings(client).json()
    other_body = get_standings(client, year=OTHER_SEASON, round=1).json()

    assert (body["round"], driver_ids(get_standings(client))) == (1, ["ann_one"])
    assert body["standings"][0]["points"] == 25.0
    assert driver_ids(get_standings(client, year=OTHER_SEASON, round=1)) == ["bob_two"]
    assert other_body["standings"][0]["points"] == 77.0
    assert get_standings(client, year=OTHER_SEASON).json()["round"] == 7


def test_an_unknown_season_is_not_found(client):
    response = get_standings(client, year=SEASON + 50)

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_a_season_below_the_minimum_is_not_found(client, db):
    below_minimum = Settings(_env_file=None).min_season - 1
    make_season(db, below_minimum)

    assert get_standings(client, year=below_minimum).status_code == 404


@pytest.mark.parametrize("value", ["0", "-1", "abc"])
def test_an_invalid_round_is_rejected(client, db, value):
    make_season(db, SEASON)

    assert get_standings(client, round=value).status_code == 422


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


def test_the_number_of_queries_does_not_depend_on_the_number_of_drivers(client, db, team):
    def add_drivers(count):
        for index in range(count):
            driver = make_driver(db, f"driver_{count}_{index}")
            make_driver_standing(db, SEASON, 1, driver, index + 1, 100 - index, constructor=team)

    add_drivers(2)
    few = count_statements(db, lambda: get_standings(client))
    add_drivers(20)
    many = count_statements(db, lambda: get_standings(client))

    assert len(get_standings(client).json()["standings"]) == 22
    assert many == few


CONSTRUCTORS_URL = "/api/seasons/{year}/standings/constructors"
CONSTRUCTOR_ROW_KEYS = {"position", "constructor", "points", "wins"}
OUT_OF_RANGE_ROUND = "99999999999999999999"


def get_constructor_standings(client, year=SEASON, **params):
    return client.get(CONSTRUCTORS_URL.format(year=year), params=params)


def constructor_ids(response):
    return [row["constructor"]["id"] for row in response.json()["standings"]]


@pytest.fixture
def constructor_rounds(db):
    first, second = make_constructor(db, "team_a"), make_constructor(db, "team_b")
    make_constructor_standing(db, SEASON, 1, first, 1, 40, wins=1)
    make_constructor_standing(db, SEASON, 1, second, 2, 20)
    make_constructor_standing(db, SEASON, 2, second, 1, 70, wins=1)
    make_constructor_standing(db, SEASON, 2, first, 2, 60, wins=1)


def test_constructor_standings_default_to_the_latest_round(client, constructor_rounds):
    body = get_constructor_standings(client).json()

    assert (body["season"], body["round"]) == (SEASON, 2)
    assert [
        (row["constructor"]["id"], row["position"], row["points"]) for row in body["standings"]
    ] == [
        ("team_b", 1, 70.0),
        ("team_a", 2, 60.0),
    ]


def test_an_explicit_constructor_round_returns_that_round(client, constructor_rounds):
    body = get_constructor_standings(client, round=1).json()

    assert body["round"] == 1
    assert [(row["constructor"]["id"], row["wins"]) for row in body["standings"]] == [
        ("team_a", 1),
        ("team_b", 0),
    ]


def test_every_constructor_field_is_present_including_a_null_position(client, db):
    make_constructor_standing(db, SEASON, 1, make_constructor(db, "team_a"), None, 0)

    body = get_constructor_standings(client).json()

    assert set(body) == {"season", "round", "standings"}
    assert set(body["standings"][0]) == CONSTRUCTOR_ROW_KEYS
    assert set(body["standings"][0]["constructor"]) == CONSTRUCTOR_KEYS
    assert body["standings"][0]["position"] is None


def test_constructor_ordering_puts_missing_positions_last(client, db):
    rows = [("team_z", None, 5), ("team_b", 2, 30), ("team_a", 2, 40), ("team_c", 1, 50)]
    for constructor_id, position, points in rows:
        make_constructor_standing(
            db, SEASON, 1, make_constructor(db, constructor_id), position, points
        )

    assert constructor_ids(get_constructor_standings(client)) == [
        "team_c",
        "team_a",
        "team_b",
        "team_z",
    ]


def test_a_constructor_round_without_standings_is_not_found(client, constructor_rounds):
    response = get_constructor_standings(client, round=3)

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_a_season_without_constructor_standings_returns_a_null_round(client, db):
    make_season(db, SEASON)

    response = get_constructor_standings(client)

    assert response.status_code == 200
    assert response.json() == {"season": SEASON, "round": None, "standings": []}


def test_constructor_standings_of_other_seasons_are_not_mixed_in(client, db):
    team = make_constructor(db, "team_a")
    make_constructor_standing(db, SEASON, 1, team, 1, 25)
    make_constructor_standing(db, OTHER_SEASON, 1, team, 1, 77)

    assert get_constructor_standings(client).json()["standings"][0]["points"] == 25.0
    assert (
        get_constructor_standings(client, year=OTHER_SEASON).json()["standings"][0]["points"]
        == 77.0
    )


def test_constructor_standings_for_an_unknown_season_are_not_found(client):
    assert get_constructor_standings(client, year=SEASON + 50).status_code == 404


@pytest.mark.parametrize("value", ["0", "-1", "abc", OUT_OF_RANGE_ROUND])
def test_an_invalid_constructor_round_is_rejected(client, db, value):
    make_season(db, SEASON)

    assert get_constructor_standings(client, round=value).status_code == 422


def test_an_out_of_range_driver_round_is_rejected(client, db):
    make_season(db, SEASON)

    assert get_standings(client, round=OUT_OF_RANGE_ROUND).status_code == 422


def test_constructor_query_count_does_not_depend_on_the_number_of_constructors(client, db):
    def add_constructors(count):
        for index in range(count):
            team = make_constructor(db, f"team_{count}_{index}")
            make_constructor_standing(db, SEASON, 1, team, index + 1, 100 - index)

    add_constructors(2)
    few = count_statements(db, lambda: get_constructor_standings(client))
    add_constructors(10)
    many = count_statements(db, lambda: get_constructor_standings(client))

    assert many == few
