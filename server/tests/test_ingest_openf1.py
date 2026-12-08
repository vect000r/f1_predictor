import datetime as dt
import logging

import pytest
from sqlalchemy import select

from factories import make_constructor, make_driver, make_race, make_result
from predictor.db.models import Driver, SessionResult
from predictor.domain import DataSource, SessionKind
from predictor.ingest.openf1 import ingest_openf1_results
from predictor.ingest.openf1_drivers import DriverKey
from predictor.ingest.results import find_race_session, upsert_race_results
from predictor.sources.jolpica import JolpicaConstructor, JolpicaDriver, JolpicaResult
from predictor.sources.openf1 import OpenF1SessionResult

SEASON = 2030
FIRST_RUN = dt.datetime(2030, 5, 5, 12, 0, tzinfo=dt.UTC)
LATER_RUN = FIRST_RUN + dt.timedelta(hours=3)
DRIVER_MAP = {
    1: DriverKey("ann", "team_a"),
    2: DriverKey("bob", "team_a"),
    3: DriverKey("cat", "team_b"),
    4: DriverKey("dan", "team_b"),
}


def make_openf1_result(number, position, durations=(), **flags):
    return OpenF1SessionResult(
        session_key=1,
        driver_number=number,
        position=position,
        points=0.0,
        laps=50,
        dnf=flags.get("dnf", False),
        dns=flags.get("dns", False),
        dsq=flags.get("dsq", False),
        durations=tuple(durations),
    )


def stored_rows(db, kind=SessionKind.RACE):
    session = find_race_session(db, SEASON, 1, kind)
    rows = db.scalars(select(SessionResult).where(SessionResult.session_id == session.id)).all()
    return {row.driver_id: row for row in rows}


@pytest.fixture
def race(db_session):
    for driver_id in ("ann", "bob", "cat", "dan"):
        make_driver(db_session, driver_id)
    make_constructor(db_session, "team_a")
    make_constructor(db_session, "team_b")
    return make_race(db_session, SEASON, 1, kinds=("qualifying", "race"))


def test_statuses_and_position_texts_are_mapped(db_session, race):
    results = [
        make_openf1_result(1, 1),
        make_openf1_result(2, None, dnf=True),
        make_openf1_result(3, None, dns=True),
        make_openf1_result(4, None, dsq=True),
    ]

    outcome = ingest_openf1_results(
        db_session, race, SessionKind.RACE, results, DRIVER_MAP, now=FIRST_RUN
    )

    stored = stored_rows(db_session)
    assert outcome.changed == 4
    assert (stored["ann"].position_text, stored["ann"].status) == ("1", "Finished")
    assert (stored["bob"].position_text, stored["bob"].status) == ("R", "Retired")
    assert (stored["cat"].position_text, stored["cat"].status) == ("W", "Did not start")
    assert (stored["dan"].position_text, stored["dan"].status) == ("D", "Disqualified")
    assert stored["ann"].source is DataSource.OPENF1
    assert (stored["ann"].constructor_id, stored["ann"].car_number, stored["ann"].grid) == (
        "team_a",
        1,
        None,
    )


def test_a_row_without_position_or_flags_has_position_text_n_and_no_status(db_session, race):
    ingest_openf1_results(
        db_session, race, SessionKind.RACE, [make_openf1_result(1, None)], DRIVER_MAP
    )

    row = stored_rows(db_session)["ann"]
    assert (row.position_text, row.status) == ("N", None)


def test_qualifying_times_are_formatted(db_session, race):
    results = [make_openf1_result(1, 1, durations=(82.0, 81.5, None)), make_openf1_result(2, 2)]

    ingest_openf1_results(db_session, race, SessionKind.QUALIFYING, results, DRIVER_MAP)

    stored = stored_rows(db_session, SessionKind.QUALIFYING)
    assert (stored["ann"].q1, stored["ann"].q2, stored["ann"].q3) == ("1:22.000", "1:21.500", None)
    assert (stored["bob"].q1, stored["bob"].q2, stored["bob"].q3) == (None, None, None)


def test_race_rows_carry_no_qualifying_times(db_session, race):
    ingest_openf1_results(
        db_session,
        race,
        SessionKind.RACE,
        [make_openf1_result(1, 1, durations=(82.0,))],
        DRIVER_MAP,
    )

    assert stored_rows(db_session)["ann"].q1 is None


def test_unmapped_numbers_are_skipped_with_one_warning(db_session, race, caplog):
    results = [make_openf1_result(1, 1), make_openf1_result(98, 2), make_openf1_result(97, 3)]

    with caplog.at_level(logging.WARNING):
        ingest_openf1_results(db_session, race, SessionKind.RACE, results, DRIVER_MAP)

    assert set(stored_rows(db_session)) == {"ann"}
    assert len(db_session.scalars(select(Driver)).all()) == 4
    assert caplog.text.count("unmapped") == 1
    assert "[97, 98]" in caplog.text


def test_a_session_with_jolpica_rows_is_left_alone(db_session, race):
    ann, team = db_session.get(Driver, "ann"), make_constructor(db_session, "team_c")
    make_result(db_session, race, "race", ann, team, 3, source="jolpica")

    outcome = ingest_openf1_results(
        db_session, race, SessionKind.RACE, [make_openf1_result(2, 1)], DRIVER_MAP
    )

    assert outcome.changed == 0
    assert set(stored_rows(db_session)) == {"ann"}


def test_a_missing_session_kind_gives_no_change(db_session, race):
    outcome = ingest_openf1_results(
        db_session, race, SessionKind.SPRINT, [make_openf1_result(1, 1)], DRIVER_MAP
    )

    assert outcome.changed == 0
    assert db_session.scalars(select(SessionResult)).all() == []


def test_an_identical_rerun_changes_nothing_and_a_change_stamps_the_row(db_session, race):
    results = [make_openf1_result(1, 1)]
    ingest_openf1_results(db_session, race, SessionKind.RACE, results, DRIVER_MAP, now=FIRST_RUN)

    same = ingest_openf1_results(
        db_session, race, SessionKind.RACE, results, DRIVER_MAP, now=LATER_RUN
    )
    changed = ingest_openf1_results(
        db_session, race, SessionKind.RACE, [make_openf1_result(1, 2)], DRIVER_MAP, now=LATER_RUN
    )

    row = stored_rows(db_session)["ann"]
    assert same.changed == 0
    assert changed.changed == 1
    assert (row.position, row.updated_at) == (2, LATER_RUN)


def test_a_later_jolpica_ingest_replaces_the_openf1_rows(db_session, race):
    ingest_openf1_results(
        db_session,
        race,
        SessionKind.RACE,
        [make_openf1_result(1, 2), make_openf1_result(2, 1)],
        DRIVER_MAP,
        now=FIRST_RUN,
    )
    jolpica_row = JolpicaResult(
        season=SEASON,
        round=1,
        driver=JolpicaDriver("ann", None, None, "Ann", "Driver", None),
        constructor=JolpicaConstructor("team_a", "Team A", None),
        car_number=1,
        position=1,
        position_text="1",
        grid=1,
        points=25.0,
        status="Finished",
        laps=50,
    )

    upsert_race_results(db_session, SessionKind.RACE, [jolpica_row], SEASON, now=LATER_RUN)

    stored = stored_rows(db_session)
    assert set(stored) == {"ann"}
    assert stored["ann"].source is DataSource.JOLPICA
    assert stored["ann"].points == 25
