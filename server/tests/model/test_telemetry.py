import datetime as dt

import pytest

from predictor.model import telemetry
from predictor.sources.openf1 import OpenF1Lap, OpenF1RaceControl, OpenF1Stint, OpenF1Weather

START = dt.datetime(2030, 3, 1, 12, 0, tzinfo=dt.UTC)
LAP = dt.timedelta(seconds=100)


def lap(number, seconds=90.0, driver=1, pit_out=False, sectors=(30.0, 30.0, 30.0), speed=300.0):
    return OpenF1Lap(driver, number, START + number * LAP, seconds, *sectors, speed, pit_out)


def stint(first=1, last=10, compound="SOFT", driver=1, number=1, age=0):
    return OpenF1Stint(driver, number, first, last, compound, age)


def control(lap_offset, category="Flag", flag=None, scope="Track", message=""):
    return OpenF1RaceControl(START + lap_offset * LAP, category, flag, scope, message)


def sample(rainfall, track=30.0, air=20.0):
    return OpenF1Weather(START, rainfall, track, air)


@pytest.mark.parametrize(
    ("opening", "closing"),
    [
        (
            control(3, "SafetyCar", scope=None, message="SAFETY CAR DEPLOYED"),
            control(5, flag="CLEAR"),
        ),
        (
            control(3, "SafetyCar", scope=None, message="VIRTUAL SAFETY CAR DEPLOYED"),
            control(5, flag="GREEN"),
        ),
        (control(3, flag="RED"), control(5, flag="GREEN")),
    ],
    ids=["safety-car", "virtual-safety-car", "red-flag"],
)
def test_interrupted_laps_are_masked(opening, closing):
    sector_clear = control(4, flag="CLEAR", scope="Sector")
    periods = telemetry.interruptions([closing, sector_clear, opening])

    kept = telemetry.green_laps([lap(n) for n in range(1, 8)], periods)

    assert [item.lap_number for item in kept] == [1, 2, 5, 6, 7]


def test_an_interruption_without_an_end_masks_the_rest_of_the_session():
    periods = telemetry.interruptions([control(3, flag="RED")])

    kept = telemetry.green_laps([lap(n) for n in range(1, 8)], periods)

    assert [item.lap_number for item in kept] == [1, 2]


def test_pit_out_slow_and_untimed_laps_are_dropped():
    laps = [lap(n) for n in range(1, 9)]
    laps[0] = lap(1, pit_out=True)
    laps[1] = lap(2, seconds=None)
    laps[2] = lap(3, seconds=90 * 1.08)
    laps[3] = lap(4, seconds=90 * 1.06)

    (pace,) = telemetry.stint_paces(laps, [stint()], [])

    assert pace.laps == 5
    assert max(pace.lap_times_ms) == 95400


def test_a_stint_needs_five_clean_laps():
    laps = [lap(n) for n in range(1, 5)]

    assert telemetry.stint_paces(laps, [stint()], []) == []


@pytest.mark.parametrize(
    "broken", [stint(compound=None), stint(first=None), stint(last=None)], ids=str
)
def test_incomplete_stints_are_ignored(broken):
    assert telemetry.stint_paces([lap(n) for n in range(1, 11)], [broken], []) == []


def test_stint_regression_recovers_the_slope_by_tyre_age():
    laps = [lap(n, seconds=90 + 0.085 * (n - 3 + 4)) for n in range(3, 13)]

    (pace,) = telemetry.stint_paces(laps, [stint(first=3, last=12, age=4)], [])

    assert pace.slope_ms_per_lap == pytest.approx(85, abs=1)
    assert pace.intercept_ms == pytest.approx(90_000, abs=1)


def test_long_run_pace_is_relative_to_the_compound_median():
    laps, stints = [], []
    for driver, soft, hard in [(1, 90.0, 93.0), (2, 91.0, 92.0), (3, 92.0, 94.0)]:
        laps += [lap(n, soft, driver) for n in range(1, 6)]
        laps += [lap(n, hard, driver) for n in range(11, 16)]
        stints += [
            stint(1, 5, "SOFT", driver, 1),
            stint(11, 15, "HARD", driver, 2),
        ]

    runs = telemetry.long_runs(telemetry.stint_paces(laps, stints, []))

    assert {driver: run.pace_ms for driver, run in runs.items()} == {1: -500, 2: -500, 3: 1000}
    assert runs[1].deg_ms == pytest.approx(0)


def test_best_times_take_each_best_separately():
    laps = [
        lap(1, 80.0, pit_out=True, speed=400.0),
        lap(2, 91.0, sectors=(29.0, 31.0, 31.0), speed=310.0),
        lap(3, 90.0, sectors=(30.0, 29.5, 30.5), speed=None),
        lap(4, None, sectors=(None, None, 28.0), speed=305.0),
    ]

    best = telemetry.best_times(laps, [])

    assert best == {1: telemetry.BestTimes(90000, 29000, 29500, 28000, 310.0)}


def test_best_times_without_any_value_are_empty():
    only = lap(1, None, sectors=(None, None, None), speed=None)

    assert telemetry.best_times([only], [])[1] == telemetry.BestTimes(*[None] * 5)


@pytest.mark.parametrize(
    ("rain", "compound_laps", "wet"),
    [
        ([0, 0], {"MEDIUM": 10}, False),
        ([0, 1], {"MEDIUM": 10}, True),
        ([0, 0], {"INTERMEDIATE": 3, "MEDIUM": 7}, True),
        ([0, 0], {"WET": 2, "MEDIUM": 8}, False),
    ],
)
def test_wet_flag_from_rainfall_or_wet_tyre_share(rain, compound_laps, wet):
    stints = [
        stint(1, length, compound, number=number)
        for number, (compound, length) in enumerate(compound_laps.items(), 1)
    ]

    summary = telemetry.weather_summary([sample(value) for value in rain], stints)

    assert summary.wet is wet
    assert summary.rainfall_share == sum(rain) / len(rain)


def test_weather_means_skip_missing_values():
    summary = telemetry.weather_summary([sample(0, 30.0, None), sample(None, 40.0, None)], [])

    assert summary == telemetry.WeatherSummary(0.0, 35.0, None, False)


def test_no_weather_data_gives_no_summary():
    assert telemetry.weather_summary([], []) is None
