import datetime as dt

import pytest
from fastapi import APIRouter, Depends

from factories import (
    make_constructor,
    make_driver,
    make_race,
    make_result,
    make_season,
    make_sync_run,
)
from model_bundles import write_bundle
from predictor.api.deps import (
    ROUND_MAX,
    YEAR_MAX,
    YEAR_MIN,
    RoundPath,
    RoundQuery,
    YearQuery,
    get_now,
    season_year,
)
from predictor.inference.store import ModelStore, write_pointer
from predictor.season import latest_sync

SEASON = 2030
NOW = dt.datetime(2030, 6, 1, 12, 0, tzinfo=dt.UTC)
DAY = dt.timedelta(days=1)
STATUS_KEYS = {
    "phase",
    "season",
    "standings_season",
    "latest_completed_round",
    "next_event",
    "last_sync_at",
    "last_sync_status",
    "model",
}
NEXT_EVENT_KEYS = {"season", "round", "race_name", "session", "starts_at"}
HUGE_NUMBER = 99999999999999999999


@pytest.fixture(autouse=True)
def fixed_now(client):
    client.app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def participants(db):
    return make_driver(db), make_constructor(db)


def add_race(db, participants, season, round_number, starts_at, completed=False, **extra):
    race = make_race(db, season, round_number, starts_at=starts_at, **extra)
    if completed:
        driver, team = participants
        make_result(db, race, "race", driver, team, 1, points=25)
        db.expire_all()
    return race


def test_status_of_an_empty_database_is_pre_season(client):
    response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json() == {**dict.fromkeys(STATUS_KEYS), "phase": "pre_season"}


def test_status_in_season_has_the_next_event_and_the_last_sync(client, db, participants):
    add_race(db, participants, SEASON, 1, NOW - 10 * DAY, completed=True)
    add_race(db, participants, SEASON, 2, NOW + 5 * DAY)
    run = make_sync_run(db, started_at=NOW - dt.timedelta(hours=2))

    body = client.get("/api/status").json()

    assert set(body) == STATUS_KEYS
    assert body["phase"] == "in_season"
    assert (body["season"], body["standings_season"], body["latest_completed_round"]) == (
        SEASON,
        SEASON,
        1,
    )
    assert set(body["next_event"]) == NEXT_EVENT_KEYS
    assert (body["next_event"]["round"], body["next_event"]["session"]) == (2, "qualifying")
    assert body["next_event"]["starts_at"].endswith("Z")
    assert body["last_sync_status"] == "ok"
    assert body["last_sync_at"] == (run.finished_at.strftime("%Y-%m-%dT%H:%M:%SZ"))


def test_status_off_season_has_no_next_event(client, db, participants):
    add_race(db, participants, SEASON, 1, NOW - 20 * DAY, completed=True)
    add_race(db, participants, SEASON, 2, NOW - 10 * DAY, completed=True)

    body = client.get("/api/status").json()

    assert (body["phase"], body["season"], body["latest_completed_round"]) == (
        "off_season",
        SEASON,
        2,
    )
    assert body["next_event"] is None


def test_status_pre_season_points_at_the_earlier_standings(client, db, participants):
    add_race(db, participants, SEASON - 1, 1, NOW - 300 * DAY, completed=True)
    add_race(db, participants, SEASON, 1, NOW + 30 * DAY)

    body = client.get("/api/status").json()

    assert body["phase"] == "pre_season"
    assert (body["season"], body["standings_season"], body["latest_completed_round"]) == (
        SEASON,
        SEASON - 1,
        None,
    )


def test_the_status_reports_the_latest_finished_sync_and_ignores_running_ones(client, db):
    make_sync_run(db, status="ok", started_at=NOW - 3 * DAY)
    failed = make_sync_run(db, status="failed", started_at=NOW - DAY)
    make_sync_run(db, status="running", started_at=NOW - dt.timedelta(minutes=5))

    body = client.get("/api/status").json()

    assert body["last_sync_status"] == "failed"
    assert body["last_sync_at"] == failed.finished_at.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_latest_sync_is_none_without_a_finished_run(db):
    assert latest_sync(db) is None

    make_sync_run(db, status="running")

    assert latest_sync(db) is None


def test_seasons_are_newest_first_with_active_and_completed_rounds(client, db, participants):
    add_race(db, participants, SEASON, 1, NOW - 20 * DAY, completed=True)
    add_race(db, participants, SEASON + 1, 1, NOW - 10 * DAY, completed=True)
    add_race(db, participants, SEASON + 1, 2, NOW + 10 * DAY)
    add_race(db, participants, SEASON + 1, 3, NOW + 20 * DAY, cancelled=True)
    make_season(db, 2020)
    make_season(db, SEASON + 2)

    response = client.get("/api/seasons")

    assert response.status_code == 200
    assert set(response.json()) == {"seasons"}
    assert response.json()["seasons"] == [
        {"year": SEASON + 2, "rounds": 0, "completed_rounds": 0},
        {"year": SEASON + 1, "rounds": 2, "completed_rounds": 1},
        {"year": SEASON, "rounds": 1, "completed_rounds": 1},
    ]


def test_seasons_of_an_empty_database_is_an_empty_list(client):
    assert client.get("/api/seasons").json() == {"seasons": []}


@pytest.fixture
def bounds_client(client):
    router = APIRouter()

    @router.get("/season/{year}")
    def read_season(year: int = Depends(season_year)):
        return {"year": year}

    @router.get("/round/{round_number}")
    def read_round(round_number: RoundPath):
        return {"round": round_number}

    @router.get("/query")
    def read_query(year: YearQuery | None = None, round: RoundQuery | None = None):
        return {"year": year, "round": round}

    client.app.include_router(router, prefix="/api/bounds")
    return client


@pytest.mark.parametrize("year", [HUGE_NUMBER, YEAR_MIN - 1, YEAR_MAX + 1, 0, -5])
def test_a_year_outside_the_bounds_is_a_422_before_any_lookup(bounds_client, year):
    assert bounds_client.get(f"/api/bounds/season/{year}").status_code == 422
    assert bounds_client.get("/api/bounds/query", params={"year": year}).status_code == 422


@pytest.mark.parametrize("round_number", [HUGE_NUMBER, 0, -1, ROUND_MAX + 1])
def test_a_round_outside_the_bounds_is_a_422(bounds_client, round_number):
    assert bounds_client.get(f"/api/bounds/round/{round_number}").status_code == 422
    assert bounds_client.get("/api/bounds/query", params={"round": round_number}).status_code == 422


def test_valid_bounds_pass_and_unknown_or_old_years_are_404(bounds_client, db):
    make_season(db, SEASON)

    assert bounds_client.get(f"/api/bounds/season/{SEASON}").json() == {"year": SEASON}
    assert bounds_client.get(f"/api/bounds/season/{SEASON + 1}").status_code == 404
    assert bounds_client.get("/api/bounds/season/2025").status_code == 404
    assert bounds_client.get(f"/api/bounds/round/{ROUND_MAX}").json() == {"round": ROUND_MAX}
    assert bounds_client.get("/api/bounds/query").json() == {"year": None, "round": None}


def test_status_reports_the_loaded_model(client, tmp_path):
    tag = "model-2030-03-04-1"
    write_bundle(tmp_path / tag)
    write_pointer(tmp_path, tag)
    client.app.state.model_store = ModelStore(tmp_path)

    body = client.get("/api/status").json()

    assert body["model"] == {
        "tag": tag,
        "created_at": "2030-03-04T05:06:07Z",
        "data_cutoff_season": 2029,
        "data_cutoff_round": 22,
        "objective": "lambdarank",
    }


def test_status_without_a_bundle_has_no_model(client, tmp_path):
    client.app.state.model_store = ModelStore(tmp_path)

    assert client.get("/api/status").json()["model"] is None
