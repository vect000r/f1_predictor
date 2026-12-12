import pytest

from factories import make_circuit, make_constructor, make_driver, make_race, make_result
from model.factories import history, quali, race, result
from predictor.ml.dump_load import parse_duration_ms
from predictor.ml.topup import classify_result as training_classification
from predictor.model.app_history import classify_result, lap_time_ms, merge_with_app_history

SEASON = 2030


@pytest.fixture
def world(db):
    team = make_constructor(db, "red")
    drivers = {name: make_driver(db, name) for name in ("ada", "bo")}
    circuit = make_circuit(db, "ring")
    return team, drivers, circuit


def app_round(db, world, number, order=("bo", "ada"), **extra):
    team, drivers, circuit = world
    stored = make_race(db, SEASON, number, circuit=circuit, **extra)
    for position, name in enumerate(order, start=1):
        make_result(db, stored, "race", drivers[name], team, position, status="Finished", grid=1)
    return stored


def bundle(*numbers):
    weekends = []
    for number in numbers:
        info = race(SEASON, number)
        weekends.append(
            (info, [result(info, "ada", position=1, clean_median_ms=80_000), quali(info, "ada")])
        )
    return history(*weekends)


def winners(merged, number):
    return [
        entry.driver_id
        for entry in merged.entries_for((SEASON, number))
        if entry.session == "race" and entry.position == 1
    ]


def test_the_bundle_is_kept_up_to_its_cutoff(db, world):
    app_round(db, world, 1)

    merged = merge_with_app_history(db, bundle(1), (SEASON, 1))

    assert winners(merged, 1) == ["ada"]


def test_app_rows_follow_the_cutoff_and_win_on_overlap(db, world):
    app_round(db, world, 2)
    app_round(db, world, 3)

    merged = merge_with_app_history(db, bundle(1, 2), (SEASON, 1))

    assert [info.round for info in merged.races] == [1, 2, 3]
    assert winners(merged, 2) == ["bo"]
    assert winners(merged, 3) == ["bo"]
    sessions = {(e.session, e.driver_id) for e in merged.entries_for((SEASON, 2))}
    assert sessions == {("race", "ada"), ("race", "bo"), ("qualifying", "ada")}
    assert all(e.clean_median_ms is None for e in merged.entries_for((SEASON, 3)))


def test_cancelled_races_are_left_out(db, world):
    app_round(db, world, 2, cancelled=True)

    merged = merge_with_app_history(db, bundle(1, 2), (SEASON, 1))

    assert [info.round for info in merged.races] == [1]
    assert not merged.entries_for((SEASON, 2))


def test_qualifying_rows_carry_the_best_time_and_openf1_rows_are_used(db, world):
    team, drivers, circuit = world
    stored = make_race(db, SEASON, 1, circuit=circuit, kinds=("qualifying", "sprint", "race"))
    make_result(db, stored, "qualifying", drivers["ada"], team, 1, q1="1:31.000", q2="1:30.500")
    make_result(
        db, stored, "sprint", drivers["ada"], team, 1, points=8, source="openf1", status="Finished"
    )

    merged = merge_with_app_history(db, history(), (SEASON - 1, 1))

    assert merged.races[0].has_sprint
    by_session = {entry.session: entry for entry in merged.entries}
    assert by_session["qualifying"].q_best_ms == 90_500
    assert (by_session["sprint"].points, by_session["sprint"].status_class) == (8, "finished")


@pytest.mark.parametrize(
    ("position_text", "status"),
    [
        ("1", "Finished"),
        ("12", "+1 Lap"),
        ("12", "Lapped"),
        ("18", "Engine"),
        ("R", "Retired"),
        ("D", "Disqualified"),
        ("W", "Did not start"),
        ("F", None),
        ("E", None),
        ("N", None),
    ],
)
def test_results_are_classified_as_in_training(position_text, status):
    assert classify_result(position_text, status) == training_classification(position_text, status)


@pytest.mark.parametrize("text", ["1:30.500", "59.9", "", None, "no time", "0"])
def test_lap_times_are_parsed_as_in_training(text):
    assert lap_time_ms(text) == parse_duration_ms(text)
