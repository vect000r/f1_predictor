import datetime as dt

import pytest
from sqlalchemy import func, select

from predictor.db.engine import make_session_factory
from predictor.db.models import (
    Base,
    ConstructorStanding,
    DriverStanding,
    SessionResult,
)
from predictor.domain import SessionKind
from predictor.settings import Settings
from predictor.sources.jolpica import (
    JolpicaCircuit,
    JolpicaConstructor,
    JolpicaConstructorStanding,
    JolpicaDriver,
    JolpicaDriverStanding,
    JolpicaQualifying,
    JolpicaRace,
    JolpicaResult,
    JolpicaSession,
)
from predictor.sync.executors import EXECUTORS
from predictor.sync.plan import TaskKind, full_tasks, make_task
from predictor.sync.runner import SyncRunner

SEASON = 2032
ROUNDS = 3
FIRST_RACE = dt.datetime(2032, 3, 14, 14, 0, tzinfo=dt.UTC)
CLOCK = dt.datetime(2032, 12, 1, 12, 0, tzinfo=dt.UTC)
DRIVER = JolpicaDriver("driver_a", "AAA", 7, "Driver", "A", None)
TEAM = JolpicaConstructor("team_a", "Team A", None)


def race(round_number):
    start = FIRST_RACE + dt.timedelta(days=7 * round_number)
    return JolpicaRace(
        season=SEASON,
        round=round_number,
        name=f"Round {round_number}",
        circuit=JolpicaCircuit("circuit_a", "Circuit A", None, None),
        date=start.date(),
        starts_at=start,
        sessions=(
            JolpicaSession(SessionKind.QUALIFYING, start - dt.timedelta(days=1)),
            JolpicaSession(SessionKind.RACE, start),
        ),
    )


def result(round_number):
    return JolpicaResult(SEASON, round_number, DRIVER, TEAM, 7, 1, "1", 1, 25.0, "Finished", 50)


class FakeJolpica:
    def __init__(self):
        self.calls = []

    def current_schedule(self):
        self.calls.append("current_schedule")
        return [race(number) for number in range(1, ROUNDS + 1)]

    def schedule(self, season):
        self.calls.append("schedule")
        return [race(number) for number in range(1, ROUNDS + 1)]

    def race_results(self, season, round_number=None):
        self.calls.append("race_results")
        rounds = [round_number] if round_number else range(1, ROUNDS + 1)
        return [result(number) for number in rounds]

    def sprint_results(self, season, round_number=None):
        self.calls.append("sprint_results")
        return []

    def qualifying(self, season, round_number=None):
        self.calls.append("qualifying")
        rounds = [round_number] if round_number else range(1, ROUNDS + 1)
        return [
            JolpicaQualifying(SEASON, n, DRIVER, TEAM, 7, 1, "1:30", None, None) for n in rounds
        ]

    def driver_standings(self, season, round_number):
        self.calls.append("driver_standings")
        return [JolpicaDriverStanding(SEASON, round_number, DRIVER, TEAM, 1, 25.0, 1)]

    def constructor_standings(self, season, round_number):
        self.calls.append("constructor_standings")
        return [JolpicaConstructorStanding(SEASON, round_number, TEAM, 1, 25.0, 1)]


class EmptyOpenF1:
    def meetings(self, year):
        return []

    def sessions(self, year):
        return []


@pytest.fixture
def session_factory(engine):
    Base.metadata.create_all(engine)
    return make_session_factory(engine)


@pytest.fixture
def jolpica():
    return FakeJolpica()


@pytest.fixture
def runner(session_factory, jolpica):
    return SyncRunner(
        session_factory,
        jolpica=jolpica,
        openf1=EmptyOpenF1(),
        settings=Settings(_env_file=None, min_season=SEASON),
        clock=lambda: CLOCK,
        executors=EXECUTORS,
    )


def count(session_factory, model):
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(model))


def test_every_task_kind_has_an_executor():
    assert set(EXECUTORS) == set(TaskKind)


def test_a_full_sync_from_an_empty_database_backfills_results_and_standings(
    runner, session_factory
):
    report = runner.run_tasks(full_tasks([SEASON]))

    assert (report.tasks_failed, report.changed > 0) == (0, True)
    assert count(session_factory, SessionResult) == 2 * ROUNDS
    assert count(session_factory, DriverStanding) == ROUNDS
    assert count(session_factory, ConstructorStanding) == ROUNDS


def test_a_second_full_sync_changes_nothing(runner):
    runner.run_tasks(full_tasks([SEASON]))

    assert runner.run_tasks(full_tasks([SEASON])).changed == 0


def test_a_full_season_uses_a_bounded_number_of_requests(runner, jolpica):
    runner.run_tasks([make_task(TaskKind.SEASON_FULL, SEASON)])

    assert len(jolpica.calls) <= 4 + 2 * ROUNDS


def test_a_cycle_from_an_empty_database_backfills_and_then_settles(runner, session_factory):
    runner.run_cycle()
    stored = count(session_factory, SessionResult)

    report = runner.run_cycle()

    assert stored == 2 * ROUNDS
    assert (report.tasks_failed, report.changed) == (0, 0)


def test_round_corrections_refetch_one_round(runner, session_factory, jolpica):
    runner.run_tasks(full_tasks([SEASON]))
    jolpica.calls.clear()

    report = runner.run_tasks([make_task(TaskKind.ROUND_CORRECTIONS, SEASON, 2)])

    assert (report.tasks_failed, report.changed) == (0, 0)
    assert "sprint_results" not in jolpica.calls
    assert {"qualifying", "race_results", "driver_standings"} <= set(jolpica.calls)


def test_stored_seasons_lists_seasons_from_the_minimum(runner, session_factory):
    runner.run_tasks([make_task(TaskKind.SCHEDULE_SEASON, SEASON)])

    assert runner.stored_seasons() == [SEASON]
