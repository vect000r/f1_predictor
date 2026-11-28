import datetime as dt

from sqlalchemy import select

from factories import (
    make_circuit,
    make_constructor,
    make_constructor_standing,
    make_driver,
    make_driver_standing,
    make_race,
    make_result,
    make_season,
    make_sync_run,
)
from predictor.db.models import Circuit, DriverStanding, Race, RaceSession, Season, SessionResult
from predictor.domain import DataSource, SessionKind

STARTS_AT = dt.datetime(2030, 5, 4, 13, 0, tzinfo=dt.UTC)


def test_a_small_season_can_be_built_and_read_back(db_session):
    race = make_race(db_session, 2030, 1, starts_at=STARTS_AT)
    first, second = make_driver(db_session, "ann_one"), make_driver(db_session, "bob_two")
    team = make_constructor(db_session)
    make_result(db_session, race, "race", first, team, 1, points=25)
    make_result(db_session, race, "race", second, team, 2, points=18, grid=1)
    make_result(db_session, race, "qualifying", second, team, 1, q3="1:20.000")
    make_driver_standing(db_session, 2030, 1, first, 1, 25, wins=1, constructor=team)
    make_constructor_standing(db_session, 2030, 1, team, 1, 43, wins=1)
    db_session.expire_all()

    loaded = db_session.scalars(select(Race)).one()
    race_session = next(s for s in loaded.sessions if s.kind is SessionKind.RACE)

    assert [result.driver.id for result in race_session.results] == ["ann_one", "bob_two"]
    assert race_session.results[0].source is DataSource.JOLPICA
    assert race_session.results[1].grid == 1
    assert db_session.scalars(select(DriverStanding)).one().constructor_id == team.id
    assert db_session.scalars(select(SessionResult)).all()[2].q3 == "1:20.000"


def test_a_race_defaults_to_qualifying_and_race_sessions(db_session):
    race = make_race(db_session, 2030, 1, starts_at=STARTS_AT)
    sessions = {session.kind: session.starts_at for session in race.sessions}

    assert set(sessions) == {SessionKind.QUALIFYING, SessionKind.RACE}
    assert sessions[SessionKind.RACE] == STARTS_AT
    assert sessions[SessionKind.QUALIFYING] == STARTS_AT - dt.timedelta(days=1)
    assert race.cancelled is False


def test_race_date_comes_from_starts_at_or_the_given_date(db_session):
    from_start = make_race(db_session, 2030, 1, starts_at=STARTS_AT)
    given = make_race(db_session, 2030, 2, date=dt.date(2030, 6, 1))
    derived = make_race(db_session, 2030, 3)

    assert from_start.date == STARTS_AT.date()
    assert (given.date, given.starts_at) == (dt.date(2030, 6, 1), None)
    assert derived.date.year == 2030
    assert all(session.starts_at is None for session in given.sessions)


def test_kinds_and_cancelled_are_respected(db_session):
    race = make_race(
        db_session, 2030, 1, kinds=("sprint_qualifying", SessionKind.SPRINT, "race"), cancelled=True
    )

    assert {session.kind for session in race.sessions} == {
        SessionKind.SPRINT_QUALIFYING,
        SessionKind.SPRINT,
        SessionKind.RACE,
    }
    assert race.cancelled is True


def test_shared_rows_are_reused(db_session):
    make_race(db_session, 2030, 1)
    make_race(db_session, 2030, 2)

    assert make_season(db_session, 2030) is make_season(db_session, 2030)
    assert make_circuit(db_session) is make_circuit(db_session)
    assert len(db_session.scalars(select(Season)).all()) == 1
    assert len(db_session.scalars(select(Circuit)).all()) == 1


def test_result_for_a_missing_session_kind_adds_the_session(db_session):
    race = make_race(db_session, 2030, 1)
    driver, team = make_driver(db_session), make_constructor(db_session)

    result = make_result(db_session, race, SessionKind.SPRINT, driver, team, None, source="openf1")

    assert db_session.get(RaceSession, result.session_id).kind is SessionKind.SPRINT
    assert (result.position_text, result.source) == ("R", DataSource.OPENF1)


def test_sync_run_defaults(db_session):
    run = make_sync_run(db_session)
    failed = make_sync_run(db_session, status="failed", tasks_failed=2, error_summary="boom")

    assert run.status == "ok"
    assert run.started_at is not None
    assert (failed.tasks_failed, failed.error_summary) == (2, "boom")
