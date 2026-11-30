from contextlib import contextmanager

from sqlalchemy import event, select

from factories import (
    make_constructor,
    make_driver,
    make_driver_standing,
    make_race,
    make_result,
)
from predictor.db.models import Driver, DriverStanding
from predictor.predictions.loaders import (
    load_prior_positions,
    load_prior_positions_by_race,
    load_race_history,
)

SEASON = 2030
MIN_SEASON = 2030
MAX_STATEMENTS_PER_LOADER = 4


@contextmanager
def recorded_selects(db):
    connection = db.get_bind()
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(connection, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(connection, "before_cursor_execute", record)


def seed_drivers(db, count=3):
    drivers = [make_driver(db, f"driver_{number}") for number in range(1, count + 1)]
    return drivers, make_constructor(db)


def ensure_driver(db, driver_id):
    return db.get(Driver, driver_id) or make_driver(db, driver_id)


def seed_standings(db, round_number, season=SEASON, order=("driver_1", "driver_2", "driver_3")):
    for position, driver_id in enumerate(order, start=1):
        driver = ensure_driver(db, driver_id)
        make_driver_standing(db, season, round_number, driver, position, points=30 - position)


def standings_positions(db, round_number, season=SEASON):
    rows = db.scalars(
        select(DriverStanding).where(
            DriverStanding.season == season, DriverStanding.round == round_number
        )
    ).all()
    return {row.driver_id: row.position for row in rows}


def test_history_is_chronological_and_skips_cancelled_and_older_seasons(db):
    for season, round_number, cancelled in [
        (SEASON + 1, 1, False),
        (SEASON, 2, False),
        (SEASON, 3, True),
        (SEASON, 1, False),
        (SEASON - 1, 1, False),
    ]:
        make_race(db, season, round_number, cancelled=cancelled)

    history = load_race_history(db, MIN_SEASON)

    assert [(race.season, race.round) for race in history] == [
        (SEASON, 1),
        (SEASON, 2),
        (SEASON + 1, 1),
    ]


def test_results_become_finishing_and_qualifying_maps(db):
    (first, second, third), team = seed_drivers(db)
    race = make_race(db, SEASON, 1, kinds=("qualifying", "sprint", "race"))
    make_result(db, race, "race", first, team, 1)
    make_result(db, race, "race", second, team, 2)
    make_result(db, race, "race", third, team, None)
    make_result(db, race, "qualifying", second, team, 1)
    make_result(db, race, "qualifying", first, team, 2)
    make_result(db, race, "qualifying", third, team, None)
    make_result(db, race, "sprint", third, team, 1)

    record = load_race_history(db, MIN_SEASON)[0]

    assert record.finishing == {"driver_1": 1, "driver_2": 2, "driver_3": None}
    assert record.qualifying == {"driver_2": 1, "driver_1": 2}
    assert record.completed is True


def test_races_that_have_not_run_have_empty_finishing(db):
    (first, second, _), team = seed_drivers(db)
    make_race(db, SEASON, 1)
    after_qualifying = make_race(db, SEASON, 2)
    make_result(db, after_qualifying, "qualifying", first, team, 1)
    make_result(db, after_qualifying, "qualifying", second, team, 2)

    untouched, qualified = load_race_history(db, MIN_SEASON)

    assert (untouched.finishing, untouched.qualifying) == ({}, {})
    assert qualified.finishing == {}
    assert qualified.qualifying == {"driver_1": 1, "driver_2": 2}
    assert qualified.completed is False


def test_the_history_loader_uses_a_fixed_number_of_statements(db):
    (first, second, third), team = seed_drivers(db)
    counts = []
    for round_number in range(1, 7):
        race = make_race(db, SEASON, round_number)
        for position, driver in enumerate((first, second, third), start=1):
            make_result(db, race, "race", driver, team, position)
            make_result(db, race, "qualifying", driver, team, position)
        if round_number in (2, 6):
            with recorded_selects(db) as statements:
                load_race_history(db, MIN_SEASON)
            counts.append(len(statements))

    assert counts[0] == counts[1]
    assert counts[0] <= MAX_STATEMENTS_PER_LOADER


def test_prior_positions_come_from_the_latest_round_strictly_before(db):
    seed_standings(db, 1, order=("driver_1", "driver_2", "driver_3"))
    seed_standings(db, 2, order=("driver_2", "driver_1", "driver_3"))
    seed_standings(db, 3, order=("driver_3", "driver_2", "driver_1"))

    assert load_prior_positions(db, SEASON, 1) == {}
    assert load_prior_positions(db, SEASON, 2) == {"driver_1": 1, "driver_2": 2, "driver_3": 3}
    assert load_prior_positions(db, SEASON, 3) == {"driver_2": 1, "driver_1": 2, "driver_3": 3}
    assert load_prior_positions(db, SEASON, 4) == {"driver_3": 1, "driver_2": 2, "driver_1": 3}


def test_prior_positions_can_come_from_the_previous_season(db):
    seed_standings(db, 1, season=SEASON - 1, order=("driver_2", "driver_1", "driver_3"))
    seed_standings(db, 2, season=SEASON - 1, order=("driver_3", "driver_2", "driver_1"))

    assert load_prior_positions(db, SEASON, 1) == {"driver_3": 1, "driver_2": 2, "driver_1": 3}


def test_drivers_without_a_standings_position_are_left_out(db):
    seed_standings(db, 1)
    driver = make_driver(db, "driver_4")
    make_driver_standing(db, SEASON, 1, driver, None, points=0)

    assert "driver_4" not in load_prior_positions(db, SEASON, 2)


def test_no_look_ahead_for_the_backtest_inputs(db):
    for round_number in (1, 2, 3):
        make_race(db, SEASON, round_number)
    seed_standings(db, 1, order=("driver_1", "driver_2", "driver_3"))
    seed_standings(db, 2, order=("driver_2", "driver_1", "driver_3"))
    seed_standings(db, 3, order=("driver_3", "driver_2", "driver_1"))
    history = load_race_history(db, MIN_SEASON)
    round_one = standings_positions(db, 1)

    before = load_prior_positions_by_race(db, history)
    for row in db.scalars(select(DriverStanding).where(DriverStanding.round >= 2)).all():
        row.position = 4 - row.position
    db.flush()
    after = load_prior_positions_by_race(db, history)

    assert before[(SEASON, 1)] == {}
    assert before[(SEASON, 2)] == round_one
    assert after[(SEASON, 2)] == round_one
    assert after[(SEASON, 3)] != before[(SEASON, 3)]
    assert after[(SEASON, 3)] == standings_positions(db, 2)


def test_the_by_race_builder_matches_the_single_race_loader(db):
    for season in (SEASON, SEASON + 1):
        for round_number in (1, 2):
            make_race(db, season, round_number)
    seed_standings(db, 1, order=("driver_1", "driver_2", "driver_3"))
    seed_standings(db, 2, order=("driver_3", "driver_1", "driver_2"))
    seed_standings(db, 1, season=SEASON + 1, order=("driver_2", "driver_3", "driver_1"))
    history = load_race_history(db, MIN_SEASON)

    by_race = load_prior_positions_by_race(db, history)

    assert set(by_race) == {(race.season, race.round) for race in history}
    for race in history:
        assert by_race[(race.season, race.round)] == load_prior_positions(
            db, race.season, race.round
        )
    assert by_race[(SEASON + 1, 1)] == standings_positions(db, 2)


def test_the_by_race_builder_uses_one_statement_and_none_for_an_empty_history(db):
    for round_number in range(1, 6):
        make_race(db, SEASON, round_number)
    seed_standings(db, 1)
    history = load_race_history(db, MIN_SEASON)

    with recorded_selects(db) as statements:
        load_prior_positions_by_race(db, history)
        load_prior_positions_by_race(db, [])
        load_prior_positions(db, SEASON, 3)

    assert len(statements) == 2
