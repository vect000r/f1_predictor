import datetime as dt

import pytest
from sqlalchemy import select

from factories import make_constructor, make_driver, make_race, make_result
from predictor.db.models import SessionResult
from predictor.domain import DataSource, SessionKind
from predictor.ingest.common import IngestResult
from predictor.settings import Settings
from predictor.sources.http import SourceUnavailableError
from predictor.sources.jolpica import (
    JolpicaCircuit,
    JolpicaConstructor,
    JolpicaDriver,
    JolpicaRace,
    JolpicaResult,
)
from predictor.sources.openf1 import OpenF1Driver, OpenF1Session, OpenF1SessionResult
from predictor.sync.executors import EXECUTORS, ExecutionContext
from predictor.sync.plan import TaskKind, make_task

SEASON = 2030
NOW = dt.datetime(2030, 6, 1, 12, 0, tzinfo=dt.UTC)
SECOND_START = dt.datetime(2030, 5, 10, 14, 0, tzinfo=dt.UTC)
CAR_NUMBER = 44
SESSION_KEY = 9001
MEETING_KEY = 77
TASK = make_task(TaskKind.SESSION_RESULTS, SEASON, 2, SessionKind.RACE)
SETTINGS = Settings(_env_file=None, min_season=SEASON)


def jolpica_result(position=1):
    return JolpicaResult(
        season=SEASON,
        round=2,
        driver=JolpicaDriver("driver_a", "AAA", CAR_NUMBER, "Driver", "A", None),
        constructor=JolpicaConstructor("team_a", "Team A", None),
        car_number=CAR_NUMBER,
        position=position,
        position_text=str(position),
        grid=1,
        points=25.0,
        status="Finished",
        laps=50,
    )


class FakeJolpica:
    def __init__(self, rows=(), error=None):
        self.rows = rows
        self.error = error

    def race_results(self, season, round_number=None):
        if self.error:
            raise self.error
        return list(self.rows)

    def current_schedule(self):
        return [
            JolpicaRace(
                season=SEASON,
                round=1,
                name="Test",
                circuit=JolpicaCircuit("circuit_a", "Circuit A", None, None),
                date=SECOND_START.date(),
                starts_at=SECOND_START,
                sessions=(),
            )
        ]


class FakeOpenF1:
    def __init__(self, error=None, results=None):
        self.error = error
        self.results = [
            OpenF1SessionResult(SESSION_KEY, CAR_NUMBER, 2, 18.0, 50, False, False, False, ())
        ]
        if results is not None:
            self.results = results

    def meetings(self, year):
        if self.error:
            raise self.error
        return []

    def sessions(self, year):
        if self.error:
            raise self.error
        start = SECOND_START
        return [
            OpenF1Session(
                SESSION_KEY, MEETING_KEY, SessionKind.RACE, start, start, year, None, None, False
            )
        ]

    def session_results(self, session_key):
        return self.results

    def drivers(self, session_key):
        return [OpenF1Driver(session_key, CAR_NUMBER, "AAA", "Driver", "A", "Team A")]


@pytest.fixture
def weekend(db_session):
    team = make_constructor(db_session)
    first = make_race(db_session, SEASON, 1, starts_at=SECOND_START - dt.timedelta(days=14))
    make_result(
        db_session,
        first,
        "race",
        make_driver(db_session, "driver_a"),
        team,
        1,
        car_number=CAR_NUMBER,
    )
    return make_race(db_session, SEASON, 2, starts_at=SECOND_START)


def run(db_session, jolpica, openf1, task=TASK):
    context = ExecutionContext(db_session, jolpica, openf1, SETTINGS, NOW)
    return EXECUTORS[task.kind](context, task)


def stored_sources(db_session):
    rows = db_session.scalars(select(SessionResult).where(SessionResult.position_text != "")).all()
    return {(row.driver_id, row.session.race.round): row.source for row in rows}


def test_jolpica_rows_are_stored_without_touching_openf1(db_session, weekend):
    result = run(db_session, FakeJolpica([jolpica_result()]), object())

    assert result.changed > 0
    assert stored_sources(db_session)[("driver_a", 2)] is DataSource.JOLPICA


def test_an_unavailable_jolpica_falls_back_to_openf1_rows(db_session, weekend):
    error = SourceUnavailableError("jolpica", "down")

    result = run(db_session, FakeJolpica(error=error), FakeOpenF1())

    row = db_session.scalars(select(SessionResult).where(SessionResult.position == 2)).one()
    assert result.changed > 0
    assert (row.driver_id, row.source) == ("driver_a", DataSource.OPENF1)


def test_a_later_jolpica_run_replaces_the_openf1_rows(db_session, weekend):
    run(db_session, FakeJolpica(error=SourceUnavailableError("jolpica", "down")), FakeOpenF1())

    run(db_session, FakeJolpica([jolpica_result()]), object())

    assert stored_sources(db_session)[("driver_a", 2)] is DataSource.JOLPICA
    rows = db_session.scalars(select(SessionResult).where(SessionResult.position == 2)).all()
    assert rows == []


def test_empty_jolpica_rows_also_use_the_fallback(db_session, weekend):
    run(db_session, FakeJolpica(), FakeOpenF1())

    assert stored_sources(db_session)[("driver_a", 2)] is DataSource.OPENF1


def test_both_sources_failing_fails_the_task(db_session, weekend):
    jolpica = FakeJolpica(error=SourceUnavailableError("jolpica", "down"))
    openf1 = FakeOpenF1(error=SourceUnavailableError("openf1", "down"))

    with pytest.raises(SourceUnavailableError):
        run(db_session, jolpica, openf1)


def test_both_sources_empty_succeeds_with_no_changes(db_session, weekend):
    assert run(db_session, FakeJolpica(), FakeOpenF1(results=[])) == IngestResult(0)


def test_a_cancellations_failure_does_not_fail_the_current_schedule(db_session):
    task = make_task(TaskKind.SCHEDULE_CURRENT)
    openf1 = FakeOpenF1(error=SourceUnavailableError("openf1", "down"))

    result = run(db_session, FakeJolpica(), openf1, task)

    assert result.changed > 0
