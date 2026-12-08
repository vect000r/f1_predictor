import datetime as dt

import pytest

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
HUGE_NUMBER = 99999999999999999999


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
