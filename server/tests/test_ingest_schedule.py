import datetime as dt
from dataclasses import replace

from sqlalchemy import select

from factories import make_constructor, make_driver, make_result
from predictor.db.models import Circuit, Race, RaceSession, Season
from predictor.domain import SessionKind
from predictor.ingest.schedule import upsert_schedule
from predictor.sources.jolpica import JolpicaCircuit, JolpicaRace, JolpicaSession

SEASON = 2030
MIN_SEASON = 2029
STARTS_AT = dt.datetime(2030, 5, 4, 13, 0, tzinfo=dt.UTC)
CIRCUIT = JolpicaCircuit("test_circuit", "Test Circuit", "Testville", "Testland")


def make_schedule_race(round_number, name="Test Grand Prix", starts_at=STARTS_AT, season=SEASON):
    sessions = (
        JolpicaSession(SessionKind.QUALIFYING, starts_at - dt.timedelta(days=1)),
        JolpicaSession(SessionKind.RACE, starts_at),
    )
    return JolpicaRace(
        season=season,
        round=round_number,
        name=name,
        circuit=CIRCUIT,
        date=starts_at.date(),
        starts_at=starts_at,
        sessions=sessions,
    )


def stored_race(db, round_number, season=SEASON):
    return db.scalars(select(Race).where(Race.season == season, Race.round == round_number)).one()


def session_kinds(db, race_row):
    rows = db.scalars(select(RaceSession).where(RaceSession.race_id == race_row.id)).all()
    return {row.kind for row in rows}


def test_schedule_is_inserted_then_an_identical_rerun_changes_nothing(db_session):
    schedule = [make_schedule_race(1), make_schedule_race(2)]

    first = upsert_schedule(db_session, schedule, MIN_SEASON)
    second = upsert_schedule(db_session, schedule, MIN_SEASON)

    race = stored_race(db_session, 1)
    assert first.changed > 0
    assert second.changed == 0
    assert (race.name, race.date, race.starts_at, race.cancelled) == (
        "Test Grand Prix",
        STARTS_AT.date(),
        STARTS_AT,
        False,
    )
    assert session_kinds(db_session, race) == {SessionKind.QUALIFYING, SessionKind.RACE}
    assert db_session.get(Season, SEASON) is not None
    assert db_session.get(Circuit, "test_circuit").locality == "Testville"


def test_a_changed_name_time_date_and_circuit_are_updated(db_session):
    upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON)
    later = STARTS_AT + dt.timedelta(days=1, hours=1)
    changed = replace(
        make_schedule_race(1, name="Renamed Grand Prix", starts_at=later),
        circuit=replace(CIRCUIT, name="Renamed Circuit"),
    )

    result = upsert_schedule(db_session, [changed], MIN_SEASON)

    race = stored_race(db_session, 1)
    assert result.changed > 0
    assert (race.name, race.date, race.starts_at) == ("Renamed Grand Prix", later.date(), later)
    assert db_session.get(Circuit, "test_circuit").name == "Renamed Circuit"
    times = {
        row.kind: row.starts_at
        for row in db_session.scalars(select(RaceSession).where(RaceSession.race_id == race.id))
    }
    assert times[SessionKind.RACE] == later


def test_a_race_without_a_time_keeps_its_date(db_session):
    race = replace(make_schedule_race(1), starts_at=None, sessions=())

    upsert_schedule(db_session, [race], MIN_SEASON)

    stored = stored_race(db_session, 1)
    assert (stored.date, stored.starts_at) == (STARTS_AT.date(), None)


def test_a_missing_round_is_cancelled_only_when_it_has_no_results(db_session):
    schedule = [make_schedule_race(number) for number in (1, 2, 3)]
    upsert_schedule(db_session, schedule, MIN_SEASON)
    driver, team = make_driver(db_session), make_constructor(db_session)
    make_result(db_session, stored_race(db_session, 2), "race", driver, team, 1)

    result = upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON)

    assert result.changed == 1
    assert stored_race(db_session, 1).cancelled is False
    assert stored_race(db_session, 2).cancelled is False
    assert stored_race(db_session, 3).cancelled is True
    assert upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON).changed == 0


def test_a_cancelled_round_that_returns_is_restored(db_session):
    upsert_schedule(db_session, [make_schedule_race(1), make_schedule_race(2)], MIN_SEASON)
    upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON)
    assert stored_race(db_session, 2).cancelled is True

    upsert_schedule(db_session, [make_schedule_race(1), make_schedule_race(2)], MIN_SEASON)

    assert stored_race(db_session, 2).cancelled is False


def test_other_seasons_are_not_cancelled(db_session):
    upsert_schedule(db_session, [make_schedule_race(1, season=MIN_SEASON)], MIN_SEASON)

    upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON)

    assert stored_race(db_session, 1, season=MIN_SEASON).cancelled is False


def test_a_season_below_the_minimum_is_ignored(db_session):
    old = make_schedule_race(1, season=MIN_SEASON - 1)

    result = upsert_schedule(db_session, [old], MIN_SEASON)

    assert result.changed == 0
    assert db_session.scalars(select(Race)).all() == []
    assert db_session.scalars(select(Season)).all() == []


def test_an_empty_schedule_changes_nothing(db_session):
    upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON)

    result = upsert_schedule(db_session, [], MIN_SEASON)

    assert result.changed == 0
    assert stored_race(db_session, 1).cancelled is False


def test_a_session_no_longer_listed_is_removed_only_without_results(db_session):
    upsert_schedule(db_session, [make_schedule_race(1), make_schedule_race(2)], MIN_SEASON)
    driver, team = make_driver(db_session), make_constructor(db_session)
    make_result(db_session, stored_race(db_session, 2), "qualifying", driver, team, 1)
    race_only = [
        replace(race, sessions=(race.sessions[1],))
        for race in (make_schedule_race(1), make_schedule_race(2))
    ]

    result = upsert_schedule(db_session, race_only, MIN_SEASON)

    assert result.changed == 1
    assert session_kinds(db_session, stored_race(db_session, 1)) == {SessionKind.RACE}
    assert session_kinds(db_session, stored_race(db_session, 2)) == {
        SessionKind.QUALIFYING,
        SessionKind.RACE,
    }


def test_the_schedule_upsert_does_not_commit(db_session):
    upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON)

    db_session.rollback()

    assert db_session.scalars(select(Race)).all() == []


def test_a_missing_round_with_only_qualifying_results_is_cancelled(db_session):
    schedule = [make_schedule_race(number) for number in (1, 2, 3)]
    upsert_schedule(db_session, schedule, MIN_SEASON)
    driver, team = make_driver(db_session), make_constructor(db_session)
    make_result(db_session, stored_race(db_session, 2), "qualifying", driver, team, 1)
    make_result(db_session, stored_race(db_session, 3), "race", driver, team, 1)

    result = upsert_schedule(db_session, [make_schedule_race(1)], MIN_SEASON)

    assert result.changed == 1
    assert stored_race(db_session, 2).cancelled is True
    assert stored_race(db_session, 3).cancelled is False
