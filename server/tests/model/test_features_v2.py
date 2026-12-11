import math

import pytest
from sqlalchemy import create_engine

from model.factories import PARAMS, history, quali, race, result
from predictor.ml.store import create_store
from predictor.model.features import (
    FEATURE_NAMES,
    LONG_RUN_MAD_CLIP,
    PRACTICE_FEATURES,
    RACE_POST,
    RACE_PRE,
    build_all,
    build_matrix,
    clip_long_runs,
)
from predictor.model.history_db import read_history
from predictor.model.records import History, SessionAggregate, SessionWeather

DRIVERS = ("alpha", "bravo", "charlie", "delta", "echo")
PACES = {"alpha": -300.0, "bravo": -100.0, "charlie": 0.0, "delta": 100.0, "echo": 250.0}
TARGET = race(2031, 2)


def run(driver, session_type="practice_2", info=TARGET, **values):
    position = DRIVERS.index(driver)
    defaults = {
        "best_lap_ms": 90_000 + 450 * position,
        "s1_ms": 30_000 + 10 * position,
        "s2_ms": 30_000 + 10 * position,
        "s3_ms": 30_000 + 10 * position,
        "speed_trap_kph": 300.0 + position,
        "long_run_pace_ms": PACES[driver],
        "long_run_deg_ms": 20.0 * (position + 1),
        "long_run_laps": 8,
    }
    return SessionAggregate(info.season, info.round, session_type, driver, **(defaults | values))


def weekend(info, order=DRIVERS):
    entries = []
    for position, driver in enumerate(order, start=1):
        team = f"team{DRIVERS.index(driver) // 2}"
        entries += [
            result(info, driver, team, position),
            quali(info, driver, team, position, 90_000 + position),
        ]
    return info, entries


def matrix(aggregates=(), weather=(), mode=RACE_PRE):
    past = history(weekend(race(2031, 1)), weekend(TARGET))
    full = History.of(past.races, past.entries, aggregates, weather)
    built = build_matrix(full, TARGET, mode, PARAMS)
    return {
        driver: dict(zip(FEATURE_NAMES[mode], row.tolist(), strict=True))
        for driver, row in zip(built.driver_ids, built.X, strict=True)
    }


def column(values, name):
    return [values[driver][name] for driver in DRIVERS]


def test_practice_aggregates_become_ranks_and_gaps():
    weather = [
        SessionWeather(2031, 2, "practice_1", 0.0, 30.0, 20.0),
        SessionWeather(2031, 2, "practice_2", 0.5, 40.0, 25.0),
        SessionWeather(2031, 2, "race", 1.0, 10.0, 10.0, wet=True),
    ]

    found = matrix([run(driver) for driver in DRIVERS], weather)

    assert column(found, "long_run_rank") == [1, 2, 3, 4, 5]
    assert column(found, "degradation_rank") == [1, 2, 3, 4, 5]
    assert column(found, "speed_trap_rank") == [5, 4, 3, 2, 1]
    assert column(found, "sector_2_rank") == [1, 2, 3, 4, 5]
    assert found["alpha"]["long_run_gap_pct"] == 0
    assert found["bravo"]["long_run_gap_pct"] == pytest.approx(200 / 90_000 * 100)
    assert found["bravo"]["practice_gap_pct"] == pytest.approx(0.5)
    assert found["echo"]["track_temp_c"] == 35.0
    assert found["echo"]["practice_rain_share"] == 0.25


def test_a_weekend_without_telemetry_gives_nan():
    found = matrix()

    for name in (*PRACTICE_FEATURES, "wet_form"):
        assert all(math.isnan(value) for value in column(found, name))


def test_a_driver_with_too_few_long_run_laps_has_no_long_run_values():
    rows = [run(driver) for driver in DRIVERS[1:]]

    found = matrix([run("alpha", long_run_laps=4), *rows])

    assert math.isnan(found["alpha"]["long_run_rank"])
    assert math.isnan(found["alpha"]["degradation_rank"])
    assert found["bravo"]["long_run_rank"] == 1


@pytest.mark.parametrize("absurd", [90_000.0, -90_000.0])
def test_one_absurd_stint_does_not_change_the_other_ranks(absurd):
    clean = [run(driver) for driver in DRIVERS[:4]]
    polluted = run("echo", long_run_pace_ms=absurd, long_run_deg_ms=absurd)

    clipped = {row.driver_id: row for row in clip_long_runs([*clean, polluted])}
    found = matrix([*clean, polluted])

    middle, spread = (0.0, 100.0) if absurd > 0 else (-100.0, 200.0)
    bound = middle + math.copysign(LONG_RUN_MAD_CLIP * spread, absurd)
    assert clipped["echo"].long_run_pace_ms == bound
    assert abs(clipped["echo"].long_run_deg_ms) < 200
    order = sorted(DRIVERS[:4], key=lambda driver: found[driver]["long_run_rank"])
    assert order == list(DRIVERS[:4])
    assert found["delta"]["long_run_gap_pct"] < 1


def test_only_the_post_qualifying_model_sees_qualifying_sectors():
    practice = [run(driver) for driver in DRIVERS]
    qualifying = [
        run(driver, "qualifying", s1_ms=40_000 - 10 * index) for index, driver in enumerate(DRIVERS)
    ]

    before = matrix([*practice, *qualifying], mode=RACE_PRE)
    after = matrix([*practice, *qualifying], mode=RACE_POST)

    assert column(before, "sector_1_rank") == [1, 2, 3, 4, 5]
    assert column(after, "sector_1_rank") == [5, 4, 3, 2, 1]


def test_wet_form_counts_only_earlier_wet_races_against_the_teammate():
    dry, wet = race(2031, 1), race(2031, 2)
    swapped = ("bravo", "alpha", *DRIVERS[2:])
    target = race(2031, 3)
    past = history(weekend(dry), weekend(wet, swapped), weekend(target))
    weather = [
        SessionWeather(2031, 1, "race", wet=False),
        SessionWeather(2031, 2, "race", wet=True),
        SessionWeather(2031, 3, "race", wet=True),
    ]
    full = History.of(past.races, past.entries, weather=weather)

    built = build_matrix(full, target, RACE_PRE, PARAMS)
    last = list(build_all(full, RACE_PRE, PARAMS))[-1][1]

    index = FEATURE_NAMES[RACE_PRE].index("wet_form")
    values = dict(zip(built.driver_ids, built.X[:, index].tolist(), strict=True))
    assert (values["alpha"], values["bravo"]) == (0, 1)
    assert last.X[:, index].tolist()[:2] == [0, 1]


def test_history_before_a_race_drops_its_telemetry():
    past = History.of(
        [race(2031, 1), TARGET],
        [],
        [run("alpha", info=race(2031, 1)), run("alpha")],
        [SessionWeather(2031, 2, "race")],
    )

    earlier = past.before(TARGET)

    assert [row.round for row in earlier.aggregates] == [1]
    assert earlier.weather == ()


def test_a_store_without_telemetry_tables_still_loads(tmp_path):
    create_store(tmp_path / "history.sqlite").dispose()
    engine = create_engine(f"sqlite:///{tmp_path / 'history.sqlite'}")

    loaded = read_history(engine)
    engine.dispose()

    assert (loaded.aggregates, loaded.weather) == ((), ())
