import datetime as dt
import logging

import pytest
from sqlalchemy import select

from factories import make_constructor, make_driver, make_race, make_result
from predictor.db.models import Driver, SessionResult
from predictor.domain import DataSource, SessionKind
from predictor.ingest.results import find_race_session, upsert_race_results
from predictor.sources.jolpica import JolpicaConstructor, JolpicaDriver, JolpicaResult

SEASON = 2030
MIN_SEASON = 2029
FIRST_RUN = dt.datetime(2030, 5, 5, 12, 0, tzinfo=dt.UTC)
LATER_RUN = FIRST_RUN + dt.timedelta(hours=3)


def make_dto(driver_id, position, points=0.0, team="team_a", round_number=1, season=SEASON):
    return JolpicaResult(
        season=season,
        round=round_number,
        driver=JolpicaDriver(driver_id, None, None, driver_id.title(), "Driver", None),
        constructor=JolpicaConstructor(team, team.title(), None),
        car_number=position,
        position=position,
        position_text=str(position),
        grid=position,
        points=points,
        status="Finished",
        laps=50,
    )


def stored_results(db, round_number=1, kind=SessionKind.RACE, season=SEASON):
    session = find_race_session(db, season, round_number, kind)
    rows = db.scalars(select(SessionResult).where(SessionResult.session_id == session.id)).all()
    return {row.driver_id: row for row in rows}


@pytest.fixture
def weekend(db_session):
    return make_race(db_session, SEASON, 1, kinds=("qualifying", "sprint", "race"))


def test_results_are_inserted_then_an_equal_rerun_changes_nothing(db_session, weekend):
    rows = [make_dto("ann", 1, 25), make_dto("bob", 2, 18)]

    first = upsert_race_results(db_session, SessionKind.RACE, rows, MIN_SEASON, now=FIRST_RUN)
    second = upsert_race_results(db_session, SessionKind.RACE, rows, MIN_SEASON, now=LATER_RUN)

    stored = stored_results(db_session)
    assert first.changed > 0
    assert second.changed == 0
    assert set(stored) == {"ann", "bob"}
    assert stored["ann"].source is DataSource.JOLPICA
    assert stored["ann"].updated_at == FIRST_RUN
    assert (stored["ann"].position, stored["ann"].grid, stored["ann"].laps) == (1, 1, 50)


def test_changed_and_half_points_are_stored_and_stamp_the_row(db_session, weekend):
    upsert_race_results(
        db_session, SessionKind.RACE, [make_dto("ann", 1, 25)], MIN_SEASON, now=FIRST_RUN
    )

    result = upsert_race_results(
        db_session, SessionKind.RACE, [make_dto("ann", 1, 12.5)], MIN_SEASON, now=LATER_RUN
    )

    row = stored_results(db_session)["ann"]
    assert result.changed == 1
    assert (row.points, row.updated_at) == (12.5, LATER_RUN)


def test_an_openf1_row_is_overwritten_and_a_stale_one_is_deleted(db_session, weekend):
    ann, bob = make_driver(db_session, "ann"), make_driver(db_session, "bob")
    team = make_constructor(db_session, "team_a")
    make_result(db_session, weekend, "race", ann, team, 2, points=18, source="openf1")
    make_result(db_session, weekend, "race", bob, team, 1, points=25, source="openf1")

    result = upsert_race_results(
        db_session, SessionKind.RACE, [make_dto("ann", 1, 25)], MIN_SEASON, now=FIRST_RUN
    )

    stored = stored_results(db_session)
    assert set(stored) == {"ann"}
    assert stored["ann"].source is DataSource.JOLPICA
    assert (stored["ann"].position, stored["ann"].points) == (1, 25)
    assert result.changed >= 2


def test_sprint_results_go_to_the_sprint_session_only(db_session, weekend):
    upsert_race_results(
        db_session, SessionKind.SPRINT, [make_dto("ann", 1, 8)], MIN_SEASON, now=FIRST_RUN
    )

    assert set(stored_results(db_session, kind=SessionKind.SPRINT)) == {"ann"}
    assert stored_results(db_session, kind=SessionKind.RACE) == {}


def test_a_round_that_is_not_stored_is_skipped_with_a_warning(db_session, weekend, caplog):
    rows = [make_dto("ann", 1, 25, round_number=9)]

    with caplog.at_level(logging.WARNING):
        result = upsert_race_results(db_session, SessionKind.RACE, rows, MIN_SEASON)

    assert result.changed == 0
    assert db_session.scalars(select(Driver)).all() == []
    assert "skipping" in caplog.text


def test_a_missing_session_kind_is_skipped(db_session):
    make_race(db_session, SEASON, 2, kinds=("qualifying", "race"))
    rows = [make_dto("ann", 1, 8, round_number=2)]

    result = upsert_race_results(db_session, SessionKind.SPRINT, rows, MIN_SEASON)

    assert result.changed == 0
    assert db_session.scalars(select(SessionResult)).all() == []


def test_a_driver_who_changes_team_keeps_one_driver_row(db_session, weekend):
    make_race(db_session, SEASON, 2)
    upsert_race_results(
        db_session, SessionKind.RACE, [make_dto("ann", 1, 25, team="team_a")], MIN_SEASON
    )

    upsert_race_results(
        db_session,
        SessionKind.RACE,
        [make_dto("ann", 1, 25, team="team_b", round_number=2)],
        MIN_SEASON,
    )

    assert len(db_session.scalars(select(Driver)).all()) == 1
    assert stored_results(db_session, 1)["ann"].constructor_id == "team_a"
    assert stored_results(db_session, 2)["ann"].constructor_id == "team_b"


def test_a_season_below_the_minimum_is_ignored(db_session):
    make_race(db_session, MIN_SEASON - 1, 1)
    rows = [make_dto("ann", 1, 25, season=MIN_SEASON - 1)]

    result = upsert_race_results(db_session, SessionKind.RACE, rows, MIN_SEASON)

    assert result.changed == 0
    assert db_session.scalars(select(Driver)).all() == []


def test_only_race_and_sprint_kinds_are_accepted(db_session):
    with pytest.raises(ValueError):
        upsert_race_results(db_session, SessionKind.QUALIFYING, [], MIN_SEASON)


def test_the_upsert_does_not_commit_and_empty_input_changes_nothing(db_session, weekend):
    assert upsert_race_results(db_session, SessionKind.RACE, [], MIN_SEASON).changed == 0
    upsert_race_results(db_session, SessionKind.RACE, [make_dto("ann", 1, 25)], MIN_SEASON)

    db_session.rollback()

    assert db_session.scalars(select(SessionResult)).all() == []
