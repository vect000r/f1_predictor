import pytest
from sqlalchemy import event

from factories import (
    make_constructor,
    make_driver,
    make_driver_standing,
    make_race,
    make_result,
    make_season,
)
from predictor.settings import Settings

SEASON = 2031
OTHER_SEASON = 2032
DRIVERS_URL = "/api/seasons/{year}/drivers"
ENTRY_KEYS = {"driver", "nationality", "permanent_number", "constructor", "standing"}
DRIVER_KEYS = {"id", "code", "given_name", "family_name"}
CONSTRUCTOR_KEYS = {"id", "name"}
STANDING_KEYS = {"position", "points"}
WITHOUT_STANDINGS = {"d_none_zulu", "d_none_alpha"}


def get_drivers(client, year=SEASON):
    return client.get(DRIVERS_URL.format(year=year))


def entries_by_driver(response):
    entries = response.json()["drivers"]
    ids = [entry["driver"]["id"] for entry in entries]
    assert len(ids) == len(set(ids))
    return {entry["driver"]["id"]: entry for entry in entries}


def listed_ids(response):
    return [entry["driver"]["id"] for entry in response.json()["drivers"]]


@pytest.fixture
def team_a(db):
    return make_constructor(db, "team_a")


@pytest.fixture
def team_b(db):
    return make_constructor(db, "team_b")


@pytest.fixture
def team_c(db):
    return make_constructor(db, "team_c")


def test_a_driver_is_listed_with_team_and_standing(client, db, team_a):
    driver = make_driver(db, "ann_one", nationality="Dutch", permanent_number=7, code="ONE")
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1, points=25)
    make_driver_standing(db, SEASON, 1, driver, 1, 25, wins=1, constructor=team_a)

    response = get_drivers(client)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"season", "drivers"}
    assert body["season"] == SEASON
    entry = body["drivers"][0]
    assert set(entry) == ENTRY_KEYS
    assert set(entry["driver"]) == DRIVER_KEYS
    assert set(entry["constructor"]) == CONSTRUCTOR_KEYS
    assert set(entry["standing"]) == STANDING_KEYS
    assert entry["driver"]["code"] == "ONE"
    assert (entry["nationality"], entry["permanent_number"]) == ("Dutch", 7)
    assert entry["constructor"] == {"id": "team_a", "name": "Team A"}
    assert entry["standing"] == {"position": 1, "points": 25.0}


def test_a_mid_season_team_change_shows_the_latest_team(client, db, team_a, team_b):
    driver = make_driver(db, "ann_one")
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1)
    make_result(db, make_race(db, SEASON, 2), "race", driver, team_b, 1)

    assert entries_by_driver(get_drivers(client))["ann_one"]["constructor"]["id"] == "team_b"


def test_within_a_round_the_race_team_beats_the_sprint_and_qualifying_teams(
    client, db, team_a, team_b, team_c
):
    race = make_race(db, SEASON, 1)
    driver = make_driver(db, "ann_one")
    make_result(db, race, "race", driver, team_a, 1)
    make_result(db, race, "sprint", driver, team_b, 1)
    make_result(db, race, "qualifying", driver, team_c, 1)

    assert entries_by_driver(get_drivers(client))["ann_one"]["constructor"]["id"] == "team_a"


def test_within_a_round_the_sprint_team_beats_the_qualifying_team(client, db, team_b, team_c):
    race = make_race(db, SEASON, 1)
    driver = make_driver(db, "ann_one")
    make_result(db, race, "sprint", driver, team_b, 1)
    make_result(db, race, "qualifying", driver, team_c, 1)

    assert entries_by_driver(get_drivers(client))["ann_one"]["constructor"]["id"] == "team_b"


def test_a_later_round_beats_a_higher_priority_session_of_an_earlier_round(
    client, db, team_a, team_c
):
    driver = make_driver(db, "ann_one")
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1)
    make_result(db, make_race(db, SEASON, 2), "qualifying", driver, team_c, 1)

    assert entries_by_driver(get_drivers(client))["ann_one"]["constructor"]["id"] == "team_c"


def test_the_standing_comes_from_the_latest_round_with_standings(client, db, team_a):
    driver = make_driver(db, "ann_one")
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1)
    make_driver_standing(db, SEASON, 1, driver, 3, 25)
    make_driver_standing(db, SEASON, 2, driver, 1, 31)

    response = get_drivers(client)

    assert listed_ids(response) == ["ann_one"]
    assert response.json()["drivers"][0]["standing"] == {"position": 1, "points": 31.0}


def test_drivers_with_standings_in_several_rounds_are_listed_once_each(client, db, team_a):
    race = make_race(db, SEASON, 1)
    first, second = make_driver(db, "ann_one"), make_driver(db, "bob_two")
    for driver, position in ((first, 1), (second, 2)):
        make_result(db, race, "race", driver, team_a, position)
    positions_and_points_by_round = {
        1: ((1, 25), (2, 18)),
        2: ((1, 43), (2, 40)),
        3: ((2, 61), (1, 65)),
    }
    for round_number, (first_row, second_row) in positions_and_points_by_round.items():
        make_driver_standing(db, SEASON, round_number, first, *first_row)
        make_driver_standing(db, SEASON, round_number, second, *second_row)

    drivers = get_drivers(client).json()["drivers"]

    assert [entry["driver"]["id"] for entry in drivers] == ["bob_two", "ann_one"]
    assert len(drivers) == 2
    assert [entry["standing"] for entry in drivers] == [
        {"position": 1, "points": 65.0},
        {"position": 2, "points": 61.0},
    ]


def test_a_driver_without_standings_has_a_null_standing(client, db, team_a):
    race = make_race(db, SEASON, 1)
    ranked, unranked = make_driver(db, "ann_one"), make_driver(db, "bob_two")
    make_result(db, race, "race", ranked, team_a, 1)
    make_result(db, race, "race", unranked, team_a, 2)
    make_driver_standing(db, SEASON, 1, ranked, 1, 25)

    entries = entries_by_driver(get_drivers(client))

    assert entries["bob_two"]["standing"] is None
    assert set(entries["bob_two"]) == ENTRY_KEYS
    assert entries["ann_one"]["standing"]["position"] == 1


def test_a_season_without_any_standings_still_lists_the_drivers(client, db, team_a):
    make_result(db, make_race(db, SEASON, 1), "race", make_driver(db, "ann_one"), team_a, 1)

    assert [entry["standing"] for entry in get_drivers(client).json()["drivers"]] == [None]


def test_drivers_are_ordered_by_position_then_family_name(client, db, team_a):
    race = make_race(db, SEASON, 1)
    rows = [
        ("d_none_zulu", "Zulu", None),
        ("d_none_alpha", "Alpha", None),
        ("d_second", "Second", 2),
        ("d_first", "First", 1),
        ("d_null_position", "Beta", None),
    ]
    for driver_id, family_name, position in rows:
        driver = make_driver(db, driver_id, family_name=family_name)
        make_result(db, race, "race", driver, team_a, 1)
        if driver_id not in WITHOUT_STANDINGS:
            make_driver_standing(db, SEASON, 1, driver, position, 10)

    assert listed_ids(get_drivers(client)) == [
        "d_first",
        "d_second",
        "d_none_alpha",
        "d_null_position",
        "d_none_zulu",
    ]


def test_drivers_without_a_result_in_the_season_are_not_listed(client, db, team_a):
    listed, standing_only, other_season = (
        make_driver(db, "ann_one"),
        make_driver(db, "bob_two"),
        make_driver(db, "cat_three"),
    )
    make_result(db, make_race(db, SEASON, 1), "race", listed, team_a, 1)
    make_driver_standing(db, SEASON, 1, standing_only, 2, 10)
    make_result(db, make_race(db, OTHER_SEASON, 1), "race", other_season, team_a, 1)

    assert listed_ids(get_drivers(client)) == ["ann_one"]
    assert listed_ids(get_drivers(client, OTHER_SEASON)) == ["cat_three"]


def test_standings_of_another_season_are_not_used(client, db, team_a):
    driver = make_driver(db, "ann_one")
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1)
    make_driver_standing(db, OTHER_SEASON, 5, driver, 1, 99)

    assert entries_by_driver(get_drivers(client))["ann_one"]["standing"] is None


def test_a_season_without_results_has_an_empty_list(client, db):
    make_season(db, SEASON)

    response = get_drivers(client)

    assert response.status_code == 200
    assert response.json() == {"season": SEASON, "drivers": []}


def test_an_unknown_season_is_not_found(client):
    response = get_drivers(client, SEASON + 50)

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_a_season_below_the_minimum_is_not_found(client, db):
    below_minimum = Settings(_env_file=None).min_season - 1
    make_season(db, below_minimum)

    assert get_drivers(client, below_minimum).status_code == 404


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


def test_the_number_of_queries_does_not_depend_on_the_number_of_drivers(client, db, team_a, team_b):
    def add_drivers(count):
        race = make_race(db, SEASON, count)
        for index in range(count):
            driver = make_driver(db, f"driver_{count}_{index}")
            make_result(db, race, "race", driver, team_a if index % 2 else team_b, index + 1)
            make_driver_standing(db, SEASON, count, driver, index + 1, 50 - index)

    add_drivers(2)
    few = count_statements(db, lambda: get_drivers(client))
    add_drivers(20)
    many = count_statements(db, lambda: get_drivers(client))

    assert len(get_drivers(client).json()["drivers"]) == 22
    assert many == few
