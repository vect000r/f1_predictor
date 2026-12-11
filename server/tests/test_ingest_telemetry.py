from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from factories import make_constructor, make_driver, make_race, make_result
from ml.test_telemetry_backfill import (
    DRIVERS,
    PRACTICE,
    QUALIFYING,
    RACE,
    FakeOpenF1,
    add_history,
    rows,
    run,
    session,
)
from predictor.db.models import PracticeAggregate, SessionWeatherSummary
from predictor.domain import SessionKind
from predictor.ingest.telemetry import ingest_telemetry
from predictor.ml import telemetry_store
from predictor.settings import Settings
from predictor.sources.openf1 import create_openf1_client
from predictor.sync.executors import EXECUTORS, ExecutionContext
from predictor.sync.plan import (
    RaceView,
    SessionView,
    TaskKind,
    TaskState,
    make_task,
    plan_tasks,
)
from predictor.sync.runner import load_race_views

NOW = datetime(2024, 7, 1, tzinfo=UTC)
RACE_START = datetime(2024, 6, 23, 12, tzinfo=UTC)
WEEKEND = [
    session(PRACTICE, "Practice 2", "2024-06-21"),
    session(QUALIFYING, "Qualifying", "2024-06-22"),
    session(RACE, "Race", "2024-06-23"),
]
SETTINGS = Settings(_env_file=None, openf1_max_per_second=1000, openf1_max_per_minute=1000)
DURATIONS = {SessionKind.QUALIFYING: timedelta(hours=1), SessionKind.RACE: timedelta(hours=2)}


@pytest.fixture
def stored_race(db):
    team = make_constructor(db)
    earlier = make_race(db, 2024, 1, starts_at=datetime(2024, 6, 9, 12, tzinfo=UTC))
    for position, (number, (driver_id, code)) in enumerate(DRIVERS.items(), start=1):
        driver = make_driver(db, driver_id, code=code)
        make_result(db, earlier, "race", driver, team, position, car_number=number)
    return make_race(db, 2024, 2, starts_at=RACE_START)


def client(fake):
    return create_openf1_client(SETTINGS, httpx.MockTransport(fake))


def ingest(db, race, session_type, fake=None, now=NOW):
    fake = fake or FakeOpenF1(WEEKEND)
    return ingest_telemetry(db, client(fake), race, session_type, now), fake


def aggregates(db):
    found = db.scalars(select(PracticeAggregate)).all()
    return {(row.session_type, row.driver_id): row for row in found}


@pytest.mark.parametrize(
    ("session_type", "endpoints"),
    [
        ("practice_2", ["laps", "stints", "race_control", "weather"]),
        ("qualifying", ["laps", "race_control"]),
        ("race", ["weather", "stints"]),
    ],
)
def test_each_session_needs_at_most_four_data_requests(db, stored_race, session_type, endpoints):
    result, fake = ingest(db, stored_race, session_type)

    assert result.changed > 0
    assert fake.paths == ["sessions", *endpoints]


def test_ingest_twice_changes_nothing(db, stored_race):
    first, _ = ingest(db, stored_race, "practice_2")
    second, _ = ingest(db, stored_race, "practice_2")

    assert first.changed == len(aggregates(db)) + 1
    assert second.changed == 0
    assert len(db.scalars(select(SessionWeatherSummary)).all()) == 1


@pytest.mark.parametrize(
    ("session_type", "now"),
    [("practice_2", datetime(2024, 6, 21, 12, 30, tzinfo=UTC)), ("practice_3", NOW)],
)
def test_an_unfinished_or_unlisted_session_fetches_no_data(db, stored_race, session_type, now):
    result, fake = ingest(db, stored_race, session_type, now=now)

    assert result.changed == 0
    assert fake.paths == ["sessions"]


def test_the_app_stores_the_same_numbers_as_the_training_store(db, stored_race, tmp_path):
    path = tmp_path / "history.sqlite"
    add_history(path)
    run(path, FakeOpenF1(WEEKEND))
    for session_type in ("practice_2", "qualifying", "race"):
        ingest(db, stored_race, session_type)
    types = {PRACTICE: "practice_2", QUALIFYING: "qualifying", RACE: "race"}
    stored = aggregates(db)

    expected = rows(path, telemetry_store.driver_session)
    assert len(stored) == len(expected) > 0
    for row in expected:
        app = stored[(types[row.pop("session_key")], row.pop("driver_id"))]
        assert {name: getattr(app, name) for name in row} == pytest.approx(row)
    stints = rows(path, telemetry_store.stint_pace)
    assert sum(len(row.stints) for row in stored.values()) == len(stints) > 0
    for row in stints:
        key = (types[row.pop("session_key")], row.pop("driver_id"))
        assert row in stored[key].stints
    weather = {row.session_type: row for row in db.scalars(select(SessionWeatherSummary))}
    for row in rows(path, telemetry_store.weather):
        app = weather[types[row.pop("session_key")]]
        assert {name: getattr(app, name) for name in row} == pytest.approx(row)


def test_the_telemetry_task_stores_the_session(db, stored_race):
    task = make_task(TaskKind.TELEMETRY, 2024, 2, session_type="qualifying")
    context = ExecutionContext(db, None, client(FakeOpenF1(WEEKEND)), SETTINGS, NOW)

    result = EXECUTORS[task.kind](context, task)

    assert task.key == "telemetry:2024:2:qualifying"
    assert result.changed == len(aggregates(db)) > 0


def test_race_views_list_the_stored_telemetry(db, stored_race):
    ingest(db, stored_race, "race")

    views = {view.round: view for view in load_race_views(db, 2024)}

    assert (views[1].telemetry, views[2].telemetry) == (frozenset(), frozenset({"race"}))


def view(kinds, stored=()):
    starts = {
        SessionKind.SPRINT_QUALIFYING: RACE_START - timedelta(days=2),
        SessionKind.QUALIFYING: RACE_START - timedelta(days=1),
        SessionKind.RACE: RACE_START,
    }
    sessions = tuple(SessionView(kind, starts[kind], True) for kind in kinds)
    return RaceView(2024, 2, False, sessions, frozenset(stored))


def planned(now, race, states=None):
    tasks = plan_tasks(now, [race], states or {}, 2024, DURATIONS)
    return [task.session_type for task in tasks if task.kind is TaskKind.TELEMETRY]


NORMAL = (SessionKind.QUALIFYING, SessionKind.RACE)
SPRINT = (SessionKind.SPRINT_QUALIFYING, SessionKind.QUALIFYING, SessionKind.RACE)
QUALIFYING_START = RACE_START - timedelta(days=1)


@pytest.mark.parametrize(
    ("kinds", "now", "expected"),
    [
        (NORMAL, QUALIFYING_START - timedelta(hours=28), []),
        (NORMAL, QUALIFYING_START - timedelta(hours=27), ["practice_1"]),
        (NORMAL, QUALIFYING_START - timedelta(hours=3), ["practice_1", "practice_2", "practice_3"]),
        (SPRINT, RACE_START - timedelta(days=2, hours=4), ["practice_1"]),
        (
            NORMAL,
            RACE_START + timedelta(hours=3),
            ["practice_1", "practice_2", "practice_3", "qualifying", "race"],
        ),
        (NORMAL, RACE_START + timedelta(days=10), []),
    ],
)
def test_telemetry_is_planned_after_each_session(kinds, now, expected):
    assert sorted(planned(now, view(kinds))) == expected


@pytest.mark.parametrize(("stored", "due"), [((), True), (("qualifying",), False)])
def test_missing_telemetry_is_retried_hourly(stored, due):
    now = QUALIFYING_START + timedelta(hours=40)
    attempt = TaskState(now - timedelta(hours=1), now - timedelta(hours=1))
    states = {"telemetry:2024:2:qualifying": attempt}

    assert ("qualifying" in planned(now, view(NORMAL, stored), states)) is due
