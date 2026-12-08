import pytest
from sqlalchemy import select

from predictor.db.models import ConstructorStanding, Driver, DriverStanding, Season
from predictor.ingest.standings import upsert_constructor_standings, upsert_driver_standings
from predictor.sources.jolpica import (
    JolpicaConstructor,
    JolpicaConstructorStanding,
    JolpicaDriver,
    JolpicaDriverStanding,
)

SEASON = 2030
MIN_SEASON = 2029


def make_driver_dto(driver_id, position, points=0.0, team="team_a", round_number=1, season=SEASON):
    return JolpicaDriverStanding(
        season=season,
        round=round_number,
        driver=JolpicaDriver(driver_id, None, None, driver_id.title(), "Driver", None),
        constructor=JolpicaConstructor(team, team.title(), None) if team else None,
        position=position,
        points=points,
        wins=1,
    )


def make_constructor_dto(team, position, points=0.0, round_number=1, season=SEASON):
    return JolpicaConstructorStanding(
        season=season,
        round=round_number,
        constructor=JolpicaConstructor(team, team.title(), None),
        position=position,
        points=points,
        wins=2,
    )


def stored_drivers(db, round_number=1, season=SEASON):
    rows = db.scalars(
        select(DriverStanding).where(
            DriverStanding.season == season, DriverStanding.round == round_number
        )
    )
    return {row.driver_id: row for row in rows}


def stored_constructors(db, round_number=1, season=SEASON):
    rows = db.scalars(
        select(ConstructorStanding).where(
            ConstructorStanding.season == season, ConstructorStanding.round == round_number
        )
    )
    return {row.constructor_id: row for row in rows}


def test_driver_standings_are_inserted_then_an_equal_rerun_changes_nothing(db_session):
    rows = [make_driver_dto("ann", 1, 25), make_driver_dto("bob", 2, 18, team="team_b")]

    first = upsert_driver_standings(db_session, rows, MIN_SEASON)
    second = upsert_driver_standings(db_session, rows, MIN_SEASON)

    stored = stored_drivers(db_session)
    assert first.changed > 0
    assert second.changed == 0
    assert set(stored) == {"ann", "bob"}
    assert (stored["ann"].position, stored["ann"].points, stored["ann"].wins) == (1, 25, 1)
    assert stored["bob"].constructor_id == "team_b"
    assert db_session.get(Season, SEASON) is not None


def test_constructor_standings_are_inserted_then_an_equal_rerun_changes_nothing(db_session):
    rows = [make_constructor_dto("team_a", 1, 40), make_constructor_dto("team_b", 2, 30)]

    first = upsert_constructor_standings(db_session, rows, MIN_SEASON)
    second = upsert_constructor_standings(db_session, rows, MIN_SEASON)

    stored = stored_constructors(db_session)
    assert first.changed > 0
    assert second.changed == 0
    assert set(stored) == {"team_a", "team_b"}
    assert (stored["team_a"].position, stored["team_a"].points, stored["team_a"].wins) == (1, 40, 2)


def test_a_changed_points_value_is_updated(db_session):
    upsert_driver_standings(db_session, [make_driver_dto("ann", 1, 25)], MIN_SEASON)
    upsert_constructor_standings(db_session, [make_constructor_dto("team_a", 1, 40)], MIN_SEASON)

    driver_result = upsert_driver_standings(db_session, [make_driver_dto("ann", 1, 43)], MIN_SEASON)
    constructor_result = upsert_constructor_standings(
        db_session, [make_constructor_dto("team_a", 1, 58)], MIN_SEASON
    )

    assert driver_result.changed == constructor_result.changed == 1
    assert stored_drivers(db_session)["ann"].points == 43
    assert stored_constructors(db_session)["team_a"].points == 58


def test_a_key_missing_from_a_later_group_is_deleted(db_session):
    upsert_driver_standings(
        db_session, [make_driver_dto("ann", 1), make_driver_dto("bob", 2)], MIN_SEASON
    )
    upsert_constructor_standings(
        db_session,
        [make_constructor_dto("team_a", 1), make_constructor_dto("team_b", 2)],
        MIN_SEASON,
    )

    driver_result = upsert_driver_standings(db_session, [make_driver_dto("ann", 1)], MIN_SEASON)
    constructor_result = upsert_constructor_standings(
        db_session, [make_constructor_dto("team_a", 1)], MIN_SEASON
    )

    assert driver_result.changed == constructor_result.changed == 1
    assert set(stored_drivers(db_session)) == {"ann"}
    assert set(stored_constructors(db_session)) == {"team_a"}


def test_other_rounds_are_left_alone(db_session):
    upsert_driver_standings(
        db_session,
        [make_driver_dto("ann", 1, round_number=1), make_driver_dto("bob", 2, round_number=2)],
        MIN_SEASON,
    )

    upsert_driver_standings(db_session, [make_driver_dto("ann", 1, round_number=1)], MIN_SEASON)

    assert set(stored_drivers(db_session, round_number=2)) == {"bob"}


def test_an_empty_group_changes_nothing(db_session):
    upsert_driver_standings(db_session, [make_driver_dto("ann", 1)], MIN_SEASON)
    upsert_constructor_standings(db_session, [make_constructor_dto("team_a", 1)], MIN_SEASON)

    assert upsert_driver_standings(db_session, [], MIN_SEASON).changed == 0
    assert upsert_constructor_standings(db_session, [], MIN_SEASON).changed == 0
    assert set(stored_drivers(db_session)) == {"ann"}
    assert set(stored_constructors(db_session)) == {"team_a"}


def test_a_season_below_min_season_is_ignored(db_session):
    old = SEASON - 5

    driver_result = upsert_driver_standings(
        db_session, [make_driver_dto("ann", 1, season=old)], MIN_SEASON
    )
    constructor_result = upsert_constructor_standings(
        db_session, [make_constructor_dto("team_a", 1, season=old)], MIN_SEASON
    )

    assert driver_result.changed == constructor_result.changed == 0
    assert stored_drivers(db_session, season=old) == {}
    assert stored_constructors(db_session, season=old) == {}
    assert db_session.get(Season, old) is None


def test_a_driver_without_a_constructor_and_a_missing_position_are_stored(db_session):
    row = make_driver_dto("ann", None, team=None)

    upsert_driver_standings(db_session, [row], MIN_SEASON)

    stored = stored_drivers(db_session)["ann"]
    assert (stored.constructor_id, stored.position) == (None, None)
    assert db_session.get(Driver, "ann") is not None


def test_ingest_does_not_commit(db_session):
    upsert_driver_standings(db_session, [make_driver_dto("ann", 1)], MIN_SEASON)

    db_session.rollback()

    assert stored_drivers(db_session) == {}


@pytest.mark.parametrize("round_number", [1, 2])
def test_each_round_is_stored_separately(db_session, round_number):
    rows = [make_driver_dto("ann", 1, round_number=1), make_driver_dto("ann", 1, round_number=2)]

    upsert_driver_standings(db_session, rows, MIN_SEASON)

    assert set(stored_drivers(db_session, round_number=round_number)) == {"ann"}
