import datetime as dt
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from factories import make_constructor, make_driver, make_race, make_result
from predictor.db.engine import make_session_factory
from predictor.db.models import (
    Base,
    ConstructorStanding,
    DriverStanding,
    Race,
    SyncRun,
    SyncTaskState,
)
from predictor.domain import SessionKind
from predictor.ingest.common import IngestResult
from predictor.settings import Settings
from predictor.sources.jolpica import (
    JolpicaCircuit,
    JolpicaConstructor,
    JolpicaConstructorStanding,
    JolpicaDriver,
    JolpicaDriverStanding,
    JolpicaRace,
    JolpicaSession,
)
from predictor.sync.executors import EXECUTORS, ExecutionContext
from predictor.sync.plan import RaceView, SessionView, TaskKind, make_task
from predictor.sync.runner import (
    SyncRunner,
    SyncRunNotFoundError,
    durations_from_settings,
    load_race_views,
    load_task_states,
)

SEASON = 2031
NOW = datetime(2031, 3, 16, 12, 0, tzinfo=UTC)
RACE_START = datetime(2031, 3, 30, 14, 0, tzinfo=UTC)


def make_settings(**overrides):
    return Settings(_env_file=None, min_season=SEASON, **overrides)


def jolpica_race(round_number=1):
    return JolpicaRace(
        season=SEASON,
        round=round_number,
        name=f"Round {round_number} Grand Prix",
        circuit=JolpicaCircuit("circuit_a", "Circuit A", "Town", "Country"),
        date=RACE_START.date(),
        starts_at=RACE_START,
        sessions=(JolpicaSession(SessionKind.RACE, RACE_START),),
    )


def driver_standing(driver_id, position, points):
    driver = JolpicaDriver(driver_id, None, None, driver_id.title(), "Driver", None)
    team = JolpicaConstructor("team_a", "Team A", None)
    return JolpicaDriverStanding(SEASON, 1, driver, team, position, points, 1)


def constructor_standing(team_id, position, points):
    team = JolpicaConstructor(team_id, team_id.title(), None)
    return JolpicaConstructorStanding(SEASON, 1, team, position, points, 2)


class FakeJolpica:
    def __init__(self):
        self.calls = []

    def current_schedule(self):
        self.calls.append("current_schedule")
        return [jolpica_race(1), jolpica_race(2)]

    def schedule(self, season):
        self.calls.append(f"schedule:{season}")
        return [jolpica_race(1)]

    def driver_standings(self, season, round_number):
        self.calls.append(f"driver_standings:{season}:{round_number}")
        return [driver_standing("ann", 1, 25), driver_standing("bob", 2, 18)]

    def constructor_standings(self, season, round_number):
        self.calls.append(f"constructor_standings:{season}:{round_number}")
        return [constructor_standing("team_a", 1, 43)]


@pytest.fixture
def session_factory(engine):
    Base.metadata.create_all(engine)
    return make_session_factory(engine)


def make_runner(session_factory, jolpica=None, executors=EXECUTORS):
    return SyncRunner(
        session_factory,
        jolpica=jolpica or FakeJolpica(),
        openf1=object(),
        settings=make_settings(),
        clock=lambda: NOW,
        executors=executors,
    )


def test_finish_run_with_an_unknown_id_raises_a_clear_lookup_error(session_factory):
    runner = make_runner(session_factory)

    with pytest.raises(SyncRunNotFoundError, match="sync run 99 not found") as error:
        runner.finish_run(99, runner.run_tasks([]))

    assert isinstance(error.value, LookupError)


def test_an_empty_database_and_one_cycle_store_the_schedule(session_factory):
    jolpica = FakeJolpica()

    report = make_runner(session_factory, jolpica).run_cycle()

    with session_factory() as session:
        stored = session.scalars(select(Race).order_by(Race.round)).all()
        run = session.scalars(select(SyncRun)).one()
    assert [race.round for race in stored] == [1, 2]
    assert jolpica.calls == ["current_schedule"]
    assert (report.tasks_run, report.tasks_failed) == (1, 0)
    assert (run.status, run.tasks_run, run.tasks_failed) == ("ok", 1, 0)
    assert run.finished_at == NOW


def test_a_second_planning_pass_runs_tasks_created_by_the_first(session_factory):
    seen = []

    def record_season_full(context, task):
        seen.append(task.key)
        raise RuntimeError("keep failing")

    executors = {**EXECUTORS, TaskKind.SEASON_FULL: record_season_full}

    report = make_runner(session_factory, executors=executors).run_cycle()

    assert seen == [f"full:{SEASON}"]
    assert (report.tasks_run, report.tasks_failed) == (2, 1)
    assert report.failed_keys == (f"full:{SEASON}",)
    with session_factory() as session:
        run = session.scalars(select(SyncRun)).one()
    assert run.status == "failed"
    assert run.error_summary == f"1 task(s) failed: full:{SEASON}"


def test_no_task_key_runs_twice_in_one_cycle(session_factory):
    runs = []

    def never_settles(context, task):
        runs.append(task.key)
        raise RuntimeError("fail")

    executors = {**EXECUTORS, TaskKind.SEASON_FULL: never_settles}

    make_runner(session_factory, executors=executors).run_cycle()

    assert len(runs) == len(set(runs)) == 1


def test_a_cycle_without_work_runs_nothing(session_factory):
    runner = make_runner(session_factory)
    runner.run_cycle()

    second = runner.run_cycle()

    assert second.tasks_run == 0
    with session_factory() as session:
        assert len(session.scalars(select(SyncRun)).all()) == 2
        assert session.get(SyncTaskState, "schedule:current").last_status == "ok"


def test_the_schedule_season_executor_stores_that_season(session_factory):
    jolpica = FakeJolpica()
    runner = make_runner(session_factory, jolpica)

    report = runner.run_tasks([make_task(TaskKind.SCHEDULE_SEASON, SEASON)])

    with session_factory() as session:
        assert [race.round for race in session.scalars(select(Race))] == [1]
    assert jolpica.calls == [f"schedule:{SEASON}"]
    assert report.changed > 0


def test_the_standings_executor_upserts_both_tables(db_session):
    jolpica = FakeJolpica()
    context = ExecutionContext(db_session, jolpica, object(), make_settings(), NOW)
    task = make_task(TaskKind.STANDINGS, SEASON, 1)

    result = EXECUTORS[TaskKind.STANDINGS](context, task)

    drivers = db_session.scalars(select(DriverStanding)).all()
    constructors = db_session.scalars(select(ConstructorStanding)).all()
    assert {row.driver_id: row.points for row in drivers} == {"ann": 25, "bob": 18}
    assert {row.constructor_id: row.points for row in constructors} == {"team_a": 43}
    assert result.changed > 0
    assert jolpica.calls == [
        f"driver_standings:{SEASON}:1",
        f"constructor_standings:{SEASON}:1",
    ]
    assert EXECUTORS[TaskKind.STANDINGS](context, task) == IngestResult(0)


def test_the_standings_executor_needs_a_round(db_session):
    context = ExecutionContext(db_session, FakeJolpica(), object(), make_settings(), NOW)

    with pytest.raises(ValueError, match="needs a season and a round"):
        EXECUTORS[TaskKind.STANDINGS](context, make_task(TaskKind.SCHEDULE_CURRENT))


def test_the_schedule_season_executor_needs_a_season(db_session):
    context = ExecutionContext(db_session, FakeJolpica(), object(), make_settings(), NOW)

    with pytest.raises(ValueError, match="needs a season"):
        EXECUTORS[TaskKind.SCHEDULE_SEASON](context, make_task(TaskKind.SCHEDULE_CURRENT))


def test_race_views_are_built_from_the_database(db_session):
    start = datetime(2031, 4, 6, 14, 0, tzinfo=UTC)
    finished = make_race(db_session, SEASON, 1, starts_at=start, kinds=("qualifying", "race"))
    make_race(db_session, SEASON, 2, cancelled=True, kinds=("race",))
    make_race(db_session, SEASON - 1, 1, kinds=("race",))
    make_result(
        db_session, finished, "race", make_driver(db_session), make_constructor(db_session), 1
    )

    views = load_race_views(db_session, SEASON)

    assert [(view.season, view.round, view.cancelled) for view in views] == [
        (SEASON, 1, False),
        (SEASON, 2, True),
    ]
    sessions = {item.kind: item for item in views[0].sessions}
    assert sessions[SessionKind.RACE] == SessionView(SessionKind.RACE, start, True)
    assert sessions[SessionKind.QUALIFYING].has_results is False
    assert views[0].completed is True
    assert isinstance(views[1], RaceView)
    assert views[1].completed is False


def test_task_states_are_loaded_by_key(db_session):
    attempt = datetime(2031, 3, 1, tzinfo=UTC)
    success = attempt - timedelta(hours=2)
    db_session.add(SyncTaskState(key="a", last_attempt_at=attempt, last_success_at=success))
    db_session.add(SyncTaskState(key="b"))
    db_session.flush()

    states = load_task_states(db_session)

    assert (states["a"].last_attempt_at, states["a"].last_success_at) == (attempt, success)
    assert (states["b"].last_attempt_at, states["b"].last_success_at) == (None, None)


def test_durations_come_from_the_settings():
    settings = make_settings(
        qualifying_duration_minutes=61, sprint_duration_minutes=62, race_duration_minutes=123
    )

    assert durations_from_settings(settings) == {
        SessionKind.QUALIFYING: dt.timedelta(minutes=61),
        SessionKind.SPRINT: dt.timedelta(minutes=62),
        SessionKind.RACE: dt.timedelta(minutes=123),
    }
