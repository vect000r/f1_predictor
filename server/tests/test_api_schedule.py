import datetime as dt
from contextlib import contextmanager

import pytest
from sqlalchemy import event

from factories import (
    make_circuit,
    make_constructor,
    make_driver,
    make_race,
    make_result,
    make_season,
)
from predictor.api.deps import get_now

SEASON = 2030
NOW = dt.datetime(2030, 6, 1, 12, 0, tzinfo=dt.UTC)
DAY = dt.timedelta(days=1)
SCHEDULE_KEYS = {"season", "races"}
RACE_KEYS = {"round", "name", "date", "circuit", "has_sprint", "status", "sessions"}
CIRCUIT_KEYS = {"id", "name", "locality", "country"}
SESSION_KEYS = {"kind", "starts_at", "has_results"}
HUGE_NUMBER = 99999999999999999999
MAX_SELECTS = 6


@pytest.fixture(autouse=True)
def fixed_now(client):
    client.app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def participants(db):
    return make_driver(db), make_constructor(db)


@contextmanager
def recorded_selects(db):
    connection = db.get_bind()
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(connection, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(connection, "before_cursor_execute", record)


def schedule_of(client, season=SEASON):
    response = client.get(f"/api/seasons/{season}/schedule")
    assert response.status_code == 200
    return response.json()


def test_the_schedule_has_exactly_the_contract_keys(client, db, participants):
    make_race(db, SEASON, 1, starts_at=NOW + 5 * DAY, kinds=("qualifying", "sprint", "race"))

    body = schedule_of(client)

    assert set(body) == SCHEDULE_KEYS
    race = body["races"][0]
    assert set(race) == RACE_KEYS
    assert set(race["circuit"]) == CIRCUIT_KEYS
    assert all(set(session) == SESSION_KEYS for session in race["sessions"])
    assert (body["season"], race["round"], race["date"]) == (SEASON, 1, "2030-06-06")
    assert race["sessions"][-1]["starts_at"].endswith("Z")


def test_races_are_ordered_by_round_and_every_status_is_reported(client, db, participants):
    driver, team = participants
    make_race(db, SEASON, 4, starts_at=NOW + 30 * DAY)
    make_race(db, SEASON, 3, starts_at=NOW + 20 * DAY, cancelled=True)
    make_race(db, SEASON, 2, starts_at=NOW + dt.timedelta(hours=2))
    done = make_race(db, SEASON, 1, starts_at=NOW - 20 * DAY)
    make_result(db, done, "race", driver, team, 1, points=25)
    db.expire_all()

    races = schedule_of(client)["races"]

    assert [race["round"] for race in races] == [1, 2, 3, 4]
    assert [race["status"] for race in races] == [
        "completed",
        "in_progress",
        "cancelled",
        "upcoming",
    ]


def test_the_sprint_flag_and_session_order(client, db):
    make_race(
        db,
        SEASON,
        1,
        starts_at=NOW + 5 * DAY,
        kinds=("race", "qualifying", "sprint", "sprint_qualifying"),
    )
    make_race(db, SEASON, 2, starts_at=NOW + 12 * DAY)

    sprint_weekend, normal_weekend = schedule_of(client)["races"]

    assert sprint_weekend["has_sprint"] is True
    assert [session["kind"] for session in sprint_weekend["sessions"]] == [
        "sprint_qualifying",
        "sprint",
        "qualifying",
        "race",
    ]
    assert normal_weekend["has_sprint"] is False
    assert [session["kind"] for session in normal_weekend["sessions"]] == ["qualifying", "race"]


def test_sessions_without_a_time_come_last_in_kind_order(client, db):
    make_race(db, SEASON, 1, date=dt.date(2030, 7, 7), kinds=("race", "sprint", "qualifying"))

    race = schedule_of(client)["races"][0]

    assert [session["kind"] for session in race["sessions"]] == ["qualifying", "sprint", "race"]
    assert all(session["starts_at"] is None for session in race["sessions"])
    assert race["date"] == "2030-07-07"


def test_has_results_is_per_session(client, db, participants):
    driver, team = participants
    race = make_race(db, SEASON, 1, starts_at=NOW + 5 * DAY)
    make_result(db, race, "qualifying", driver, team, 1)
    db.expire_all()

    sessions = schedule_of(client)["races"][0]["sessions"]

    assert {session["kind"]: session["has_results"] for session in sessions} == {
        "qualifying": True,
        "race": False,
    }


def test_the_circuit_is_included(client, db):
    circuit = make_circuit(db, "test_circuit", locality="Testville", country="Testland")
    make_race(db, SEASON, 1, starts_at=NOW + DAY, circuit=circuit)

    body = schedule_of(client)

    assert body["races"][0]["circuit"] == {
        "id": "test_circuit",
        "name": "Test Circuit",
        "locality": "Testville",
        "country": "Testland",
    }


def test_a_season_without_races_has_an_empty_list(client, db):
    make_season(db, SEASON)

    assert schedule_of(client) == {"season": SEASON, "races": []}


@pytest.mark.parametrize("year", [SEASON + 1, 2025])
def test_an_unknown_or_too_old_season_is_a_404(client, db, year):
    make_season(db, SEASON)

    assert client.get(f"/api/seasons/{year}/schedule").status_code == 404


@pytest.mark.parametrize("year", [HUGE_NUMBER, 1949, 2101])
def test_a_year_outside_the_bounds_is_a_422(client, year):
    assert client.get(f"/api/seasons/{year}/schedule").status_code == 422


def test_the_schedule_uses_a_fixed_number_of_statements(client, db, participants):
    driver, team = participants
    counts = []
    for round_number in range(1, 7):
        race = make_race(db, SEASON, round_number, starts_at=NOW + round_number * DAY)
        make_result(db, race, "race", driver, team, 1)
        if round_number in (2, 6):
            db.expire_all()
            with recorded_selects(db) as statements:
                schedule_of(client)
            counts.append(len(statements))

    assert counts[0] == counts[1]
    assert counts[0] <= MAX_SELECTS
