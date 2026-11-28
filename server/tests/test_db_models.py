from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from predictor.db.models import (
    Circuit,
    Constructor,
    ConstructorStanding,
    Driver,
    DriverStanding,
    Race,
    RaceSession,
    Season,
    SessionResult,
    SyncRun,
)
from predictor.domain import DataSource, SessionKind

MOMENT = datetime(2026, 3, 15, 5, 0, tzinfo=UTC)
RACE_DAY = date(2026, 3, 15)


def seed_reference_data(session):
    session.add_all(
        [
            Season(year=2026),
            Circuit(id="albert_park", name="Albert Park"),
            Driver(id="norris", given_name="Lando", family_name="Norris"),
            Constructor(id="mclaren", name="McLaren"),
        ]
    )
    session.flush()


def make_race(round_number=1):
    return Race(
        season=2026, round=round_number, name="Race", date=RACE_DAY, circuit_id="albert_park"
    )


def make_result(session_id, driver_id="norris"):
    return SessionResult(
        session_id=session_id,
        driver_id=driver_id,
        constructor_id="mclaren",
        position_text="1",
        source=DataSource.JOLPICA,
        updated_at=MOMENT,
    )


def seed_race_with_result(session):
    seed_reference_data(session)
    race = make_race()
    race.sessions.append(RaceSession(kind=SessionKind.RACE))
    session.add(race)
    session.flush()
    session.add(make_result(race.sessions[0].id))
    session.flush()
    return race


def test_duplicate_race_is_rejected(db_session):
    seed_reference_data(db_session)
    db_session.add_all([make_race(), make_race()])

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_duplicate_result_is_rejected(db_session):
    race = seed_race_with_result(db_session)
    db_session.add(make_result(race.sessions[0].id))

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_duplicate_driver_standing_is_rejected(db_session):
    seed_reference_data(db_session)
    db_session.add_all(
        [
            DriverStanding(season=2026, round=1, driver_id="norris", points=p, wins=0)
            for p in (25, 18)
        ]
    )

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_duplicate_constructor_standing_is_rejected(db_session):
    seed_reference_data(db_session)
    db_session.add_all(
        [
            ConstructorStanding(season=2026, round=1, constructor_id="mclaren", points=p, wins=0)
            for p in (25, 18)
        ]
    )

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_deleting_a_race_deletes_sessions_and_results(db_session):
    race = seed_race_with_result(db_session)

    db_session.delete(race)
    db_session.flush()

    assert db_session.scalars(select(RaceSession)).all() == []
    assert db_session.scalars(select(SessionResult)).all() == []


def test_database_cascade_removes_children_without_the_orm(db_session):
    seed_race_with_result(db_session)

    db_session.execute(text("delete from races"))

    assert db_session.execute(text("select count(*) from sessions")).scalar_one() == 0
    assert db_session.execute(text("select count(*) from session_results")).scalar_one() == 0


def test_enums_are_stored_as_strings_and_load_as_members(db_session):
    seed_race_with_result(db_session)
    db_session.expire_all()

    stored = db_session.execute(text("select kind from sessions")).scalar_one()
    stored_source = db_session.execute(text("select source from session_results")).scalar_one()

    assert (stored, stored_source) == ("race", "jolpica")
    assert db_session.scalars(select(RaceSession)).one().kind is SessionKind.RACE
    assert db_session.scalars(select(SessionResult)).one().source is DataSource.JOLPICA


def test_aware_datetimes_come_back_as_utc(db_session):
    seed_reference_data(db_session)
    race = make_race()
    race.starts_at = datetime(2026, 3, 15, 7, 0, tzinfo=timezone(timedelta(hours=2)))
    db_session.add(race)
    db_session.flush()
    db_session.expire_all()

    loaded = db_session.scalars(select(Race)).one()

    assert loaded.starts_at == MOMENT
    assert loaded.starts_at.utcoffset() == timedelta(0)
    assert loaded.date == RACE_DAY


def test_race_date_is_required(db_session):
    seed_reference_data(db_session)
    db_session.add(Race(season=2026, round=1, name="Race", circuit_id="albert_park"))

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_sync_run_error_summary_accepts_500_characters(db_session):
    db_session.add(SyncRun(started_at=MOMENT, status="failed", error_summary="x" * 500))
    db_session.flush()
    db_session.expire_all()

    assert len(db_session.scalars(select(SyncRun)).one().error_summary) == 500
