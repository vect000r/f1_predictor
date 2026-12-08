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

SEASON = 2031
OTHER_SEASON = 2032
DETAIL_URL = "/api/seasons/{year}/drivers/{driver_id}"
DETAIL_KEYS = {
    "season",
    "driver",
    "nationality",
    "permanent_number",
    "constructors",
    "standing",
    "results",
}
ROUND_KEYS = {
    "round",
    "race_name",
    "qualifying_position",
    "grid",
    "position",
    "position_text",
    "points",
    "sprint_points",
}
STANDING_KEYS = {"position", "points", "wins"}
OUT_OF_RANGE_YEAR = "99999999999999999999"


def get_detail(client, driver_id="ann_one", year=SEASON):
    return client.get(DETAIL_URL.format(year=year, driver_id=driver_id))


@pytest.fixture
def driver(db):
    return make_driver(db, "ann_one", nationality="Dutch", permanent_number=7, code="ONE")


@pytest.fixture
def team_a(db):
    return make_constructor(db, "team_a")


@pytest.fixture
def team_b(db):
    return make_constructor(db, "team_b")


def test_a_round_with_a_sprint_reports_race_and_sprint_values(client, db, driver, team_a):
    race = make_race(db, SEASON, 1, name="Sprint GP", kinds=("qualifying", "sprint", "race"))
    make_result(db, race, "qualifying", driver, team_a, 3)
    make_result(db, race, "sprint", driver, team_a, 2, points=7)
    make_result(db, race, "race", driver, team_a, 1, points=25, grid=3)

    body = get_detail(client).json()

    assert set(body) == DETAIL_KEYS
    assert (body["season"], body["nationality"], body["permanent_number"]) == (SEASON, "Dutch", 7)
    assert body["driver"]["id"] == "ann_one"
    assert body["results"] == [
        {
            "round": 1,
            "race_name": "Sprint GP",
            "qualifying_position": 3,
            "grid": 3,
            "position": 1,
            "position_text": "1",
            "points": 25.0,
            "sprint_points": 7.0,
        }
    ]
    assert set(body["results"][0]) == ROUND_KEYS


def test_a_round_without_a_sprint_has_null_sprint_points(client, db, driver, team_a):
    race = make_race(db, SEASON, 1, kinds=("qualifying", "race"))
    make_result(db, race, "qualifying", driver, team_a, 2)
    make_result(db, race, "race", driver, team_a, 4, points=12)

    assert get_detail(client).json()["results"][0]["sprint_points"] is None


def test_a_sprint_session_without_a_row_for_the_driver_has_null_sprint_points(
    client, db, driver, team_a
):
    race = make_race(db, SEASON, 1, kinds=("qualifying", "sprint", "race"))
    make_result(db, race, "race", driver, team_a, 4, points=12)
    make_result(db, race, "sprint", make_driver(db, "bob_two"), team_a, 1, points=8)

    assert get_detail(client).json()["results"][0]["sprint_points"] is None


def test_a_qualifying_only_round_has_null_race_fields_and_zero_points(client, db, driver, team_a):
    race = make_race(db, SEASON, 1, kinds=("qualifying", "race"))
    make_result(db, race, "qualifying", driver, team_a, 5)

    entry = get_detail(client).json()["results"][0]

    assert entry["qualifying_position"] == 5
    assert (entry["grid"], entry["position"], entry["position_text"]) == (None, None, None)
    assert entry["points"] == 0


def test_rounds_are_ascending_and_constructors_follow_first_appearance(
    client, db, driver, team_a, team_b
):
    late = make_race(db, SEASON, 3, name="Third GP")
    early = make_race(db, SEASON, 1, name="First GP")
    middle = make_race(db, SEASON, 2, name="Second GP")
    make_result(db, late, "race", driver, team_a, 1, points=25)
    make_result(db, early, "race", driver, team_b, 2, points=18)
    make_result(db, middle, "race", driver, team_b, 3, points=15)

    body = get_detail(client).json()

    assert [entry["round"] for entry in body["results"]] == [1, 2, 3]
    assert [entry["race_name"] for entry in body["results"]] == [
        "First GP",
        "Second GP",
        "Third GP",
    ]
    assert [entry["id"] for entry in body["constructors"]] == ["team_b", "team_a"]


def test_the_standing_comes_from_the_latest_standings_round(client, db, driver, team_a):
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1, points=25)
    make_driver_standing(db, SEASON, 1, driver, 3, 10, wins=0)
    make_driver_standing(db, SEASON, 2, driver, 1, 35, wins=2)

    standing = get_detail(client).json()["standing"]

    assert set(standing) == STANDING_KEYS
    assert standing == {"position": 1, "points": 35.0, "wins": 2}


def test_a_driver_without_standings_has_a_null_standing(client, db, driver, team_a):
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1, points=25)

    assert get_detail(client).json()["standing"] is None


def test_a_driver_absent_from_the_latest_standings_round_has_a_null_standing(
    client, db, driver, team_a
):
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1, points=25)
    make_driver_standing(db, SEASON, 1, driver, 1, 25)
    make_driver_standing(db, SEASON, 2, make_driver(db, "bob_two"), 1, 40)

    assert get_detail(client).json()["standing"] is None


def test_results_of_other_seasons_and_drivers_are_not_mixed_in(client, db, driver, team_a):
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1, points=25)
    make_result(db, make_race(db, SEASON, 2), "race", make_driver(db, "bob_two"), team_a, 1)
    make_result(db, make_race(db, OTHER_SEASON, 1), "race", driver, team_a, 5, points=10)

    body = get_detail(client).json()

    assert [entry["round"] for entry in body["results"]] == [1]
    assert body["results"][0]["points"] == 25.0


@pytest.mark.parametrize("driver_id", ["Bad-ID", "UPPER", "with space", "x" * 65])
def test_an_invalid_driver_id_is_rejected(client, db, driver_id):
    make_season(db, SEASON)

    assert get_detail(client, driver_id=driver_id).status_code == 422


def test_an_unknown_driver_is_not_found(client, db, driver, team_a):
    make_result(db, make_race(db, SEASON, 1), "race", driver, team_a, 1)

    response = get_detail(client, driver_id="nobody_here")

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_a_driver_without_results_in_the_season_is_not_found(client, db, driver, team_a):
    make_result(db, make_race(db, OTHER_SEASON, 1), "race", driver, team_a, 1)
    make_season(db, SEASON)

    assert get_detail(client).status_code == 404


def test_an_unknown_season_is_not_found(client):
    assert get_detail(client, year=SEASON + 50).status_code == 404


def test_an_out_of_range_season_is_rejected(client):
    assert get_detail(client, year=OUT_OF_RANGE_YEAR).status_code == 422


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


def test_the_number_of_queries_does_not_depend_on_the_number_of_rounds(client, db, driver, team_a):
    def add_rounds(first, last):
        for round_number in range(first, last):
            race = make_race(db, SEASON, round_number, kinds=("qualifying", "sprint", "race"))
            make_result(db, race, "qualifying", driver, team_a, 1)
            make_result(db, race, "sprint", driver, team_a, 1, points=8)
            make_result(db, race, "race", driver, team_a, 1, points=25)

    add_rounds(1, 3)
    few = count_statements(db, lambda: get_detail(client))
    add_rounds(3, 12)
    many = count_statements(db, lambda: get_detail(client))

    assert len(get_detail(client).json()["results"]) == 11
    assert many == few
