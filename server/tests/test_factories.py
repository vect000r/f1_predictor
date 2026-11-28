import datetime as dt

import pytest
from sqlalchemy import select

from factories import (
    REFERENCE_TIME,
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
    assert sessions[SessionKind.QUALIFYING] == STARTS_AT - dt.timedelta(hours=23)
    assert race.cancelled is False


def test_race_date_is_the_given_date_when_there_is_no_start(db_session):
    race = make_race(db_session, 2030, 1, date=dt.date(2030, 6, 1))

    assert (race.date, race.starts_at) == (dt.date(2030, 6, 1), None)
    assert all(session.starts_at is None for session in race.sessions)


def test_race_date_is_the_utc_day_of_the_start(db_session):
    race = make_race(db_session, 2030, 1, starts_at=STARTS_AT)

    assert race.date == dt.date(2030, 5, 4)


def test_race_date_uses_the_utc_day_for_other_time_zones(db_session):
    late_evening = dt.datetime(2030, 5, 11, 23, 30, tzinfo=dt.timezone(dt.timedelta(hours=-5)))

    race = make_race(db_session, 2030, 1, starts_at=late_evening)

    assert race.date == dt.date(2030, 5, 12)


def test_matching_date_and_start_are_accepted(db_session):
    race = make_race(db_session, 2030, 1, starts_at=STARTS_AT, date=dt.date(2030, 5, 4))

    assert race.date == dt.date(2030, 5, 4)


def test_conflicting_date_and_start_are_rejected(db_session):
    with pytest.raises(ValueError, match="date does not match starts_at"):
        make_race(db_session, 2030, 1, starts_at=STARTS_AT, date=dt.date(2030, 5, 5))

    assert db_session.scalars(select(Race)).all() == []


def test_without_date_or_start_the_date_is_derived_from_season_and_round(db_session):
    first = make_race(db_session, 2030, 1)
    second = make_race(db_session, 2030, 2)

    assert first.date == dt.date(2030, 1, 8)
    assert second.date - first.date == dt.timedelta(days=7)


def test_session_defaults_follow_a_sprint_weekend(db_session):
    kinds = ("race", "qualifying", "sprint", "sprint_qualifying")

    race = make_race(db_session, 2030, 1, starts_at=STARTS_AT, kinds=kinds)
    times = {session.kind: session.starts_at for session in race.sessions}
    ordered = [
        times[SessionKind.SPRINT_QUALIFYING],
        times[SessionKind.SPRINT],
        times[SessionKind.QUALIFYING],
        times[SessionKind.RACE],
    ]

    assert ordered == sorted(set(ordered))
    assert ordered == [
        STARTS_AT - dt.timedelta(days=2, hours=-2),
        STARTS_AT - dt.timedelta(days=1, hours=3),
        STARTS_AT - dt.timedelta(days=1, hours=-1),
        STARTS_AT,
    ]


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


def test_finished_sync_runs_have_a_finish_time_and_running_ones_do_not(db_session):
    finished = make_sync_run(db_session)
    failed = make_sync_run(db_session, status="failed", tasks_failed=2, error_summary="boom")
    running = make_sync_run(db_session, status="running")

    assert finished.status == "ok"
    assert finished.finished_at == finished.started_at + dt.timedelta(minutes=1)
    assert failed.finished_at is not None
    assert (failed.tasks_failed, failed.error_summary) == (2, "boom")
    assert running.finished_at is None


def test_a_running_sync_run_cannot_have_a_finish_time(db_session):
    with pytest.raises(ValueError):
        make_sync_run(db_session, status="running", finished_at=REFERENCE_TIME)


def test_defaults_do_not_depend_on_the_wall_clock(db_session):
    race = make_race(db_session, 2030, 1)
    driver, team = make_driver(db_session), make_constructor(db_session)

    first = make_result(db_session, race, "race", driver, team, 1)
    other = make_driver(db_session, "other_driver")
    second = make_result(db_session, race, "race", other, team, 2)

    assert first.updated_at == second.updated_at == REFERENCE_TIME
    assert make_sync_run(db_session).started_at == REFERENCE_TIME
