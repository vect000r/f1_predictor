import datetime as dt
import logging

import pytest
from sqlalchemy import select

from factories import make_constructor, make_driver, make_race, make_result
from predictor.db.models import Driver, SessionResult
from predictor.domain import DataSource, SessionKind
from predictor.ingest.qualifying import upsert_qualifying
from predictor.ingest.results import find_race_session
from predictor.sources.jolpica import JolpicaConstructor, JolpicaDriver, JolpicaQualifying

SEASON = 2030
MIN_SEASON = 2029
FIRST_RUN = dt.datetime(2030, 5, 5, 12, 0, tzinfo=dt.UTC)
LATER_RUN = FIRST_RUN + dt.timedelta(hours=3)


def make_dto(driver_id, position, q3="1:20.000", round_number=1, season=SEASON):
    return JolpicaQualifying(
        season=season,
        round=round_number,
        driver=JolpicaDriver(driver_id, None, None, driver_id.title(), "Driver", None),
        constructor=JolpicaConstructor("team_a", "Team A", None),
        car_number=position,
        position=position,
        q1="1:22.000",
        q2="1:21.000",
        q3=q3,
    )


def stored_rows(db, round_number=1):
    session = find_race_session(db, SEASON, round_number, SessionKind.QUALIFYING)
    rows = db.scalars(select(SessionResult).where(SessionResult.session_id == session.id)).all()
    return {row.driver_id: row for row in rows}


@pytest.fixture
def weekend(db_session):
    return make_race(db_session, SEASON, 1, kinds=("qualifying", "race"))


def test_qualifying_is_inserted_then_an_equal_rerun_changes_nothing(db_session, weekend):
    rows = [make_dto("ann", 1), make_dto("bob", 2, q3=None)]

    first = upsert_qualifying(db_session, rows, MIN_SEASON, now=FIRST_RUN)
    second = upsert_qualifying(db_session, rows, MIN_SEASON, now=LATER_RUN)

    stored = stored_rows(db_session)
    assert first.changed > 0
    assert second.changed == 0
    assert stored["ann"].source is DataSource.JOLPICA
    assert stored["ann"].updated_at == FIRST_RUN
    assert (stored["ann"].q1, stored["ann"].q2, stored["ann"].q3) == (
        "1:22.000",
        "1:21.000",
        "1:20.000",
    )
    assert (stored["ann"].position_text, stored["ann"].grid, stored["ann"].points) == ("1", None, 0)
    assert stored["bob"].q3 is None


def test_changed_times_are_updated_and_stamp_the_row(db_session, weekend):
    upsert_qualifying(db_session, [make_dto("ann", 1)], MIN_SEASON, now=FIRST_RUN)

    result = upsert_qualifying(
        db_session, [make_dto("ann", 1, q3="1:19.500")], MIN_SEASON, now=LATER_RUN
    )

    row = stored_rows(db_session)["ann"]
    assert result.changed == 1
    assert (row.q3, row.updated_at) == ("1:19.500", LATER_RUN)


def test_an_openf1_qualifying_row_is_overwritten_and_a_stale_one_deleted(db_session, weekend):
    ann, bob = make_driver(db_session, "ann"), make_driver(db_session, "bob")
    team = make_constructor(db_session, "team_a")
    make_result(db_session, weekend, "qualifying", ann, team, 2, source="openf1")
    make_result(db_session, weekend, "qualifying", bob, team, 1, source="openf1")

    upsert_qualifying(db_session, [make_dto("ann", 1)], MIN_SEASON, now=FIRST_RUN)

    stored = stored_rows(db_session)
    assert set(stored) == {"ann"}
    assert stored["ann"].source is DataSource.JOLPICA
    assert stored["ann"].position == 1


def test_a_round_that_is_not_stored_is_skipped_with_a_warning(db_session, weekend, caplog):
    with caplog.at_level(logging.WARNING):
        result = upsert_qualifying(db_session, [make_dto("ann", 1, round_number=9)], MIN_SEASON)

    assert result.changed == 0
    assert db_session.scalars(select(Driver)).all() == []
    assert "skipping" in caplog.text


def test_a_season_below_the_minimum_is_ignored(db_session, weekend):
    result = upsert_qualifying(db_session, [make_dto("ann", 1, season=2020)], MIN_SEASON)

    assert result.changed == 0
    assert db_session.scalars(select(SessionResult)).all() == []
