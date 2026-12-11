import io
import zipfile
from datetime import date

import pytest
from sqlalchemy import select

from ml.dump_fixture import build_dump, default_tables, session_entry
from predictor.ml import store
from predictor.ml.dump import DumpError
from predictor.ml.dump_load import (
    RaceLap,
    aggregate_race_laps,
    classify_status,
    lap_stats,
    load_dump,
    parse_duration_ms,
)


def load(tmp_path, content, start_season=1996):
    engine = store.create_store(tmp_path / "history.sqlite")
    with engine.begin() as connection, zipfile.ZipFile(io.BytesIO(content)) as archive:
        skipped = load_dump(archive, connection, start_season)
    return engine, skipped


def rows_of(engine, table):
    with engine.connect() as connection:
        return [row._asdict() for row in connection.execute(select(table))]


def entries_by_key(engine):
    return {(row["session"], row["driver_id"]): row for row in rows_of(engine, store.entries)}


@pytest.mark.parametrize(
    ("status", "classified", "expected"),
    [
        ("0", True, "finished"),
        ("1", True, "lapped"),
        ("1", False, "dnf"),
        ("10", False, "dnf"),
        ("11", True, "dnf"),
        ("20", False, "dsq"),
        ("30", False, "dns"),
        ("40", False, "dnq"),
        ("41", False, "dnq"),
        ("99", False, "dnf"),
        ("99", True, None),
    ],
)
def test_status_classes(status, classified, expected):
    assert classify_status(status, classified) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("00:01:16.29", 76290),
        ("1:26.123", 86123),
        ("23.456", 23456),
        ("", None),
        (None, None),
        ("soon", None),
    ],
)
def test_durations(text, expected):
    assert parse_duration_ms(text) == expected


def test_clean_median_excludes_first_pit_and_slow_laps():
    laps = [
        (1, 90_000, False),
        (2, 90_000, False),
        (3, 91_000, False),
        (4, 92_000, True),
        (5, 93_000, False),
        (6, 92_000, False),
        (7, 99_000, False),
        (8, 91_000, False),
    ]

    stats = lap_stats(laps)

    assert (stats.laps, stats.best_ms, stats.median_ms) == (8, 90_000, 91_500)
    assert stats.clean_median_ms == 91_000


def test_clean_median_is_empty_without_clean_laps():
    assert lap_stats([(1, 90_000, False)]).clean_median_ms is None


def race_lap(round_number, number):
    return RaceLap((2030, round_number), "alpha", number, 90_000, False)


def test_laps_are_aggregated_one_race_at_a_time():
    consumed = []

    def stream():
        for round_number in (1, 2, 3):
            for number in (1, 2):
                consumed.append((round_number, number))
                yield race_lap(round_number, number)

    results = aggregate_race_laps(stream())

    assert next(results)[0] == (2030, 1)
    assert consumed == [(1, 1), (1, 2), (2, 1)]
    assert [race for race, _, _ in results] == [(2030, 2), (2030, 3)]


def test_split_race_laps_are_rejected():
    laps = [race_lap(1, 1), race_lap(2, 1), race_lap(1, 2)]

    with pytest.raises(DumpError):
        list(aggregate_race_laps(laps))


@pytest.mark.parametrize("shuffle", [False, True])
def test_dump_is_loaded_into_the_store(tmp_path, shuffle):
    engine, skipped = load(tmp_path, build_dump(shuffle=shuffle))

    assert skipped == 0
    assert rows_of(engine, store.races) == [
        {
            "season": 2030,
            "round": 1,
            "date": date(2030, 3, 1),
            "name": "First Prix",
            "circuit_id": "ring",
            "has_sprint": True,
        }
    ]
    drivers = {row["id"]: row for row in rows_of(engine, store.drivers)}
    assert drivers["alpha"]["date_of_birth"] == date(2000, 1, 2)
    assert (drivers["bravo"]["code"], drivers["bravo"]["date_of_birth"]) == (None, None)
    assert rows_of(engine, store.constructors) == [{"id": "team", "name": "Team"}]
    entries = entries_by_key(engine)
    assert set(entries) == {
        ("qualifying", "alpha"),
        ("qualifying", "bravo"),
        ("sprint", "alpha"),
        ("race", "alpha"),
        ("race", "bravo"),
    }
    race = entries[("race", "alpha")]
    assert (race["grid"], race["position"], race["points"], race["laps"]) == (1, 1, 25, 6)
    assert (race["car_number"], race["status_class"]) == (7, "finished")
    assert entries[("sprint", "alpha")]["status_class"] == "lapped"
    assert entries[("race", "bravo")]["status_class"] == "dnf"


def test_qualifying_uses_the_last_segment_and_the_best_lap(tmp_path):
    engine, _ = load(tmp_path, build_dump())

    entries = entries_by_key(engine)

    assert entries[("qualifying", "alpha")]["position"] == 1
    assert entries[("qualifying", "alpha")]["q_best_ms"] == 80250
    assert entries[("qualifying", "bravo")]["q_best_ms"] is None


def test_pit_and_lap_statistics(tmp_path):
    engine, _ = load(tmp_path, build_dump())

    assert rows_of(engine, store.pit_stats) == [
        {"season": 2030, "round": 1, "driver_id": "alpha", "stops": 1, "total_ms": 22500}
    ]
    stats = {row["driver_id"]: row for row in rows_of(engine, store.lap_stats)}
    assert (stats["alpha"]["laps"], stats["alpha"]["best_ms"]) == (6, 90_000)
    assert stats["alpha"]["clean_median_ms"] == 91_000
    assert stats["bravo"]["clean_median_ms"] is None


def test_seasons_before_the_start_are_ignored(tmp_path):
    everything, _ = load(tmp_path / "all", build_dump(), start_season=1990)
    recent, _ = load(tmp_path / "recent", build_dump(), start_season=1991)

    assert sorted(row["season"] for row in rows_of(everything, store.races)) == [1990, 2030]
    assert [row["season"] for row in rows_of(recent, store.races)] == [2030]


def test_unreadable_rows_are_skipped_and_counted(tmp_path):
    tables = default_tables()
    tables["sessionentry"] += [
        session_entry("20", "3", "4", status="99"),
        session_entry("21", "999", "4", status="0"),
        session_entry("22", "2", "5", status="0"),
    ]

    engine, skipped = load(tmp_path, build_dump(tables))

    assert skipped == 3
    assert ("sprint", "bravo") not in entries_by_key(engine)
