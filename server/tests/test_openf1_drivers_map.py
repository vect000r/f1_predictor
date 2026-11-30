import json
from pathlib import Path

import pytest
from sqlalchemy import event, func, select

from factories import make_constructor, make_driver, make_race, make_result
from predictor.db.models import Constructor, Driver, Race
from predictor.ingest.openf1_drivers import DriverKey, build_driver_map
from predictor.sources.openf1 import OpenF1Driver, parse_driver

SEASON = 2031
OTHER_SEASON = 2032
FIXTURE = Path(__file__).parent / "fixtures" / "openf1" / "drivers_race_11420.json"


def listed(number, acronym=None):
    return OpenF1Driver(1, number, acronym, None, None, None)


def race_for(db, season, round_number):
    existing = db.scalar(select(Race).where(Race.season == season, Race.round == round_number))
    return existing or make_race(db, season, round_number)


def result(db, round_number, driver, team, season=SEASON, kind="race", **extra):
    race = race_for(db, season, round_number)
    return make_result(db, race, kind, driver, team, 1, **extra)


@pytest.fixture
def team_a(db):
    return make_constructor(db, "team_a")


@pytest.fixture
def team_b(db):
    return make_constructor(db, "team_b")


def test_a_car_number_maps_to_the_driver_and_team_of_its_latest_round(db, team_a, team_b):
    driver = make_driver(db, "ann_one", code="ONE")
    result(db, 1, driver, team_a, car_number=7)
    result(db, 2, driver, team_b, car_number=7)

    assert build_driver_map(db, SEASON, [listed(7)]) == {7: DriverKey("ann_one", "team_b")}


def test_the_latest_round_decides_when_a_number_changes_hands(db, team_a, team_b):
    first, second = make_driver(db, "ann_one"), make_driver(db, "bob_two")
    result(db, 1, first, team_a, car_number=7)
    result(db, 2, second, team_b, car_number=7)

    assert build_driver_map(db, SEASON, [listed(7)])[7] == DriverKey("bob_two", "team_b")


def test_within_a_round_the_race_result_decides_before_qualifying(db, team_a, team_b):
    race = race_for(db, SEASON, 1)
    first, second = make_driver(db, "ann_one"), make_driver(db, "bob_two")
    make_result(db, race, "race", first, team_a, 1, car_number=7)
    make_result(db, race, "qualifying", second, team_b, 1, car_number=7)

    assert build_driver_map(db, SEASON, [listed(7)])[7].driver_id == "ann_one"


def test_an_acronym_maps_by_driver_code_with_the_latest_team(db, team_a, team_b):
    driver = make_driver(db, "ann_one", code="ONE")
    result(db, 1, driver, team_a)
    result(db, 2, driver, team_b)

    assert build_driver_map(db, SEASON, [listed(99, "one")]) == {99: DriverKey("ann_one", "team_b")}


def test_a_car_number_wins_over_an_acronym(db, team_a, team_b):
    first, second = make_driver(db, "ann_one", code="ONE"), make_driver(db, "bob_two", code="TWO")
    result(db, 1, first, team_a, car_number=7)
    result(db, 1, second, team_b, car_number=8)

    assert build_driver_map(db, SEASON, [listed(7, "TWO")])[7].driver_id == "ann_one"


def test_unknown_drivers_are_left_out_and_no_rows_are_created(db, team_a):
    result(db, 1, make_driver(db, "ann_one", code="ONE"), team_a, car_number=7)
    rows_before = (
        db.scalar(select(func.count(Driver.id))),
        db.scalar(select(func.count(Constructor.id))),
    )

    mapping = build_driver_map(db, SEASON, [listed(55, "XYZ"), listed(56)])

    assert mapping == {}
    assert rows_before == (
        db.scalar(select(func.count(Driver.id))),
        db.scalar(select(func.count(Constructor.id))),
    )


def test_a_driver_code_without_a_result_in_the_season_is_unmapped(db, team_a):
    make_driver(db, "ann_one", code="ONE")
    result(db, 1, make_driver(db, "bob_two", code="TWO"), team_a, season=OTHER_SEASON)

    assert build_driver_map(db, SEASON, [listed(1, "ONE"), listed(2, "TWO")]) == {}


def test_results_of_other_seasons_are_ignored(db, team_a, team_b):
    driver = make_driver(db, "ann_one", code="ONE")
    result(db, 1, driver, team_a, car_number=7)
    result(db, 9, driver, team_b, season=OTHER_SEASON, car_number=7)

    assert build_driver_map(db, SEASON, [listed(7)])[7].constructor_id == "team_a"
    assert build_driver_map(db, OTHER_SEASON, [listed(7)])[7].constructor_id == "team_b"


def test_an_acronym_shared_by_two_drivers_is_unmapped(db, team_a):
    result(db, 1, make_driver(db, "ann_one", code="ONE"), team_a)
    result(db, 1, make_driver(db, "bob_two", code="ONE"), team_a)

    assert build_driver_map(db, SEASON, [listed(7, "ONE")]) == {}


def test_a_missing_number_and_acronym_gives_an_empty_map(db):
    assert build_driver_map(db, SEASON, []) == {}


def test_recorded_openf1_drivers_map_by_car_number(db, team_a, team_b):
    raw = json.loads(FIXTURE.read_text())
    listed_drivers = [parse_driver(row) for row in raw]
    known = listed_drivers[:3]
    for index, driver in enumerate(known):
        result(
            db,
            index + 1,
            make_driver(db, f"driver_{driver.driver_number}"),
            team_a if index % 2 else team_b,
            car_number=driver.driver_number,
        )

    mapping = build_driver_map(db, SEASON, listed_drivers)

    assert set(mapping) == {driver.driver_number for driver in known}
    assert {key.driver_id for key in mapping.values()} == {
        f"driver_{driver.driver_number}" for driver in known
    }


def count_statements(db, action):
    statements = []

    def record(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    connection = db.get_bind()
    event.listen(connection, "before_cursor_execute", record)
    try:
        action()
    finally:
        event.remove(connection, "before_cursor_execute", record)
    return len(statements)


def test_the_number_of_queries_does_not_depend_on_the_number_of_drivers(db, team_a):
    for number in range(1, 22):
        driver = make_driver(db, f"driver_{number}", code=f"D{number:02d}")
        result(db, 1, driver, team_a, car_number=number)

    few = count_statements(db, lambda: build_driver_map(db, SEASON, [listed(1), listed(90, "D02")]))
    many = count_statements(
        db,
        lambda: build_driver_map(
            db,
            SEASON,
            [listed(n) for n in range(1, 11)]
            + [listed(90 + n, f"D{n:02d}") for n in range(11, 22)],
        ),
    )

    assert many == few
