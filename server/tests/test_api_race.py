import datetime as dt

import pytest
from sqlalchemy import event

from factories import make_constructor, make_driver, make_race, make_result
from predictor.api.deps import get_now

SEASON = 2030
NOW = dt.datetime(2030, 6, 1, 12, 0, tzinfo=dt.UTC)
DAY = dt.timedelta(days=1)
DETAIL_KEYS = {
    "season",
    "round",
    "name",
    "date",
    "circuit",
    "has_sprint",
    "status",
    "sessions",
    "results",
}
RESULTS_KEYS = {"qualifying", "sprint", "race"}
QUALIFYING_KEYS = {"position", "driver", "constructor", "car_number", "q1", "q2", "q3"}
DRIVER_KEYS = {"id", "code", "given_name", "family_name"}
CONSTRUCTOR_KEYS = {"id", "name"}
RESULT_KEYS = {
    "position",
    "position_text",
    "driver",
    "constructor",
    "car_number",
    "grid",
    "points",
    "status",
    "laps",
    "source",
}
HUGE_NUMBER = 99999999999999999999
MAX_STATEMENTS = 5


@pytest.fixture(autouse=True)
def fixed_now(client):
    client.app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def weekend(db):
    return make_race(db, SEASON, 1, starts_at=NOW + 5 * DAY)


def race_of(client, round_number=1, season=SEASON):
    response = client.get(f"/api/seasons/{season}/races/{round_number}")
    assert response.status_code == 200
    return response.json()


def test_the_race_detail_has_exactly_the_contract_keys(client, db, weekend):
    driver = make_driver(db, code=None)
    make_result(
        db, weekend, "qualifying", driver, make_constructor(db), 1, q1="1:30.0", q2=None, q3=None
    )

    body = race_of(client)

    assert set(body) == DETAIL_KEYS
    assert set(body["results"]) == RESULTS_KEYS
    row = body["results"]["qualifying"][0]
    assert set(row) == QUALIFYING_KEYS
    assert set(row["driver"]) == DRIVER_KEYS
    assert set(row["constructor"]) == CONSTRUCTOR_KEYS
    assert (row["driver"]["code"], row["car_number"]) == (None, None)
    assert (row["q1"], row["q2"], row["q3"]) == ("1:30.0", None, None)


def test_the_summary_fields_come_with_the_detail(client, db, weekend):
    body = race_of(client)

    assert (body["season"], body["round"], body["status"]) == (SEASON, 1, "upcoming")
    assert body["name"] == "Round 1 Grand Prix"
    assert [session["kind"] for session in body["sessions"]] == ["qualifying", "race"]
    assert body["has_sprint"] is False


def test_qualifying_rows_are_ordered_with_null_positions_last(client, db, weekend):
    team = make_constructor(db)
    for driver_id, position in (("zed", 2), ("amy", None), ("bob", 1), ("cat", None)):
        make_result(db, weekend, "qualifying", make_driver(db, driver_id), team, position)

    rows = race_of(client)["results"]["qualifying"]

    assert [(row["driver"]["id"], row["position"]) for row in rows] == [
        ("bob", 1),
        ("zed", 2),
        ("amy", None),
        ("cat", None),
    ]


def test_a_race_without_results_has_empty_arrays(client, db, weekend):
    assert race_of(client)["results"] == {"qualifying": [], "sprint": [], "race": []}


def test_an_unknown_round_is_a_404(client, db, weekend):
    assert client.get(f"/api/seasons/{SEASON}/races/2").status_code == 404


@pytest.mark.parametrize("round_number", [0, 100, HUGE_NUMBER, "abc"])
def test_a_bad_round_is_a_422(client, db, weekend, round_number):
    assert client.get(f"/api/seasons/{SEASON}/races/{round_number}").status_code == 422


@pytest.mark.parametrize("year", [SEASON + 1, 2025])
def test_an_unknown_or_too_old_season_is_a_404(client, db, weekend, year):
    assert client.get(f"/api/seasons/{year}/races/1").status_code == 404


def test_a_year_outside_the_bounds_is_a_422(client):
    assert client.get(f"/api/seasons/{HUGE_NUMBER}/races/1").status_code == 422


def test_sprint_and_race_rows_have_exactly_the_contract_keys(client, db):
    race = make_race(db, SEASON, 1, starts_at=NOW - 5 * DAY, kinds=("qualifying", "sprint", "race"))
    driver, team = make_driver(db), make_constructor(db)
    make_result(db, race, "sprint", driver, team, 3, points=6.0, grid=4, status="Finished", laps=19)
    make_result(db, race, "race", driver, team, 1, points=25.0, grid=2, status="Finished", laps=57)

    body = race_of(client)

    sprint, winner = body["results"]["sprint"][0], body["results"]["race"][0]
    assert set(sprint) == set(winner) == RESULT_KEYS
    assert body["has_sprint"] is True
    assert (sprint["position"], sprint["points"], sprint["grid"], sprint["laps"]) == (3, 6.0, 4, 19)
    assert (winner["position"], winner["points"], winner["source"]) == (1, 25.0, "jolpica")
    assert winner["driver"]["id"] == driver.id
    assert winner["constructor"]["id"] == team.id
    assert body["results"]["qualifying"] == []


def test_an_openf1_row_is_reported_as_such(client, db, weekend):
    make_result(
        db, weekend, "race", make_driver(db), make_constructor(db), 1, source="openf1", laps=None
    )

    row = race_of(client)["results"]["race"][0]

    assert (row["source"], row["laps"]) == ("openf1", None)


def test_race_rows_sort_null_positions_last_then_by_text_and_driver(client, db, weekend):
    team = make_constructor(db)
    entries = [
        ("zed", None, "W"),
        ("amy", None, "R"),
        ("bob", 2, "2"),
        ("cat", 1, "1"),
        ("dan", None, "R"),
    ]
    for driver_id, position, text in entries:
        make_result(
            db, weekend, "race", make_driver(db, driver_id), team, position, position_text=text
        )

    rows = race_of(client)["results"]["race"]

    assert [row["driver"]["id"] for row in rows] == ["cat", "bob", "amy", "dan", "zed"]


def test_a_full_weekend_uses_a_bounded_number_of_statements(client, db):
    race = make_race(db, SEASON, 1, starts_at=NOW - DAY, kinds=("qualifying", "sprint", "race"))
    team = make_constructor(db)
    for index in range(1, 6):
        driver = make_driver(db, f"driver_{index}")
        for kind in ("qualifying", "sprint", "race"):
            make_result(db, race, kind, driver, team, index)
    db.expire_all()
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(db.get_bind(), "before_cursor_execute", record)
    try:
        body = race_of(client)
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", record)

    assert len(body["results"]["race"]) == 5
    assert 0 < len(statements) <= MAX_STATEMENTS
