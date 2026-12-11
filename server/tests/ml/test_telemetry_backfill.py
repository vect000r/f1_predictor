import re
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine, inspect, select, text

from predictor.ml import __main__ as cli
from predictor.ml import backfill, store, telemetry_store
from predictor.ml.telemetry_backfill import TelemetryReport, find_round, run_telemetry_backfill
from predictor.settings import Settings

FIXTURES = Path(__file__).parent.parent / "fixtures" / "openf1"
PRACTICE, RACE, QUALIFYING = 9533, 9531, 9999
RECORDED = {PRACTICE: "practice_9533", RACE: "race_9531", QUALIFYING: "practice_9533"}
NOW = datetime(2024, 7, 1, tzinfo=UTC)
DRIVERS = {1: ("max", "VER"), 4: ("lando", "NOR"), 44: ("lewis", "HAM")}
H_TABLES = set(store.metadata.tables)


def session(key, name, day, **overrides):
    return {
        "session_key": key,
        "meeting_key": 1,
        "session_name": name,
        "date_start": f"{day}T12:00:00+00:00",
        "date_end": f"{day}T13:00:00+00:00",
        "year": 2024,
        **overrides,
    }


SESSIONS = [
    session(PRACTICE, "Practice 2", "2024-06-21"),
    session(QUALIFYING, "Qualifying", "2024-06-22"),
    session(RACE, "Race", "2024-06-09"),
    session(1, "Day 1", "2024-06-21"),
    session(2, "Race", "2024-06-23", is_cancelled=True),
    session(3, "Race", "2024-07-01", date_end="2024-06-30T23:45:00+00:00"),
    session(4, "Race", "2024-05-01"),
]


class FakeOpenF1:
    def __init__(self, sessions=SESSIONS, drivers=()):
        self.sessions = sessions
        self.drivers = list(drivers)
        self.paths = []

    def __call__(self, request):
        endpoint = request.url.path.rsplit("/", 1)[-1]
        self.paths.append(endpoint)
        if endpoint == "sessions":
            rows = [s for s in self.sessions if str(s["year"]) == request.url.params["year"]]
            return httpx.Response(200, json=rows)
        if endpoint == "drivers":
            return httpx.Response(200, json=self.drivers)
        name = RECORDED.get(int(request.url.params["session_key"]))
        if name is None:
            return httpx.Response(404, json={"detail": "No results found."})
        return httpx.Response(200, content=(FIXTURES / f"{endpoint}_{name}.json").read_bytes())


def add_history(path, numbers=None):
    engine = store.create_store(path)
    numbers = numbers or {(1, number): driver for number, (driver, _) in DRIVERS.items()}
    with engine.begin() as connection:
        store.insert_rows(
            connection,
            store.races,
            [
                {
                    "season": 2024,
                    "round": round_number,
                    "date": day,
                    "name": "Prix",
                    "circuit_id": "ring",
                    "has_sprint": False,
                }
                for round_number, day in [(1, date(2024, 6, 9)), (2, date(2024, 6, 23))]
            ],
        )
        store.insert_rows(
            connection,
            store.drivers,
            [
                {"id": driver, "code": code, "given_name": "A", "family_name": "B"}
                for driver, code in DRIVERS.values()
            ],
        )
        store.insert_rows(
            connection,
            store.entries,
            [
                {
                    "season": 2024,
                    "round": round_number,
                    "session": "race",
                    "driver_id": driver,
                    "constructor_id": "team",
                    "car_number": number,
                    "status_class": store.FINISHED,
                }
                for (round_number, number), driver in numbers.items()
            ],
        )
    engine.dispose()


def run(path, fake, **options):
    return run_telemetry_backfill(
        Settings(_env_file=None, openf1_max_per_second=1000, openf1_max_per_minute=1000),
        path,
        transport=httpx.MockTransport(fake),
        clock=lambda: NOW,
        **options,
    )


def rows(path, table):
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        result = [row._asdict() for row in connection.execute(select(table))]
    engine.dispose()
    return result


@pytest.fixture
def path(tmp_path):
    target = tmp_path / "history.sqlite"
    add_history(target)
    return target


def test_backfill_writes_aggregates_for_each_session_type(path):
    report = run(path, FakeOpenF1())

    assert (report.sessions, report.unmapped_sessions, report.unmapped_drivers) == (3, 1, 0)
    assert report.requests == 2 + 4 + 2 + 2
    assert {r["session_key"]: r["round"] for r in rows(path, telemetry_store.sessions)} == {
        RACE: 1,
        PRACTICE: 2,
        QUALIFYING: 2,
    }
    by_session = rows(path, telemetry_store.driver_session)
    practice = [r for r in by_session if r["session_key"] == PRACTICE]
    qualifying = [r for r in by_session if r["session_key"] == QUALIFYING]
    assert any(r["long_run_pace_ms"] is not None for r in practice)
    assert all(r["best_lap_ms"] for r in practice)
    assert {r["driver_id"] for r in qualifying} == {"max", "lando", "lewis"}
    assert all(r["best_lap_ms"] and r["s1_ms"] and r["speed_trap_kph"] for r in qualifying)
    assert all(r["long_run_pace_ms"] is None for r in qualifying)
    assert {r["session_key"] for r in rows(path, telemetry_store.stint_pace)} == {PRACTICE}
    assert all(
        r["tyre_age_end"] >= r["tyre_age_start"] for r in rows(path, telemetry_store.stint_pace)
    )
    weather = {r["session_key"]: r["wet"] for r in rows(path, telemetry_store.weather)}
    assert set(weather) == {RACE, PRACTICE}
    assert weather[RACE]


def test_no_raw_lap_table_is_written(path):
    run(path, FakeOpenF1())

    engine = create_engine(f"sqlite:///{path}")
    assert set(inspect(engine).get_table_names()) == H_TABLES | {
        "t_sessions",
        "t_driver_session",
        "t_stint_pace",
        "t_weather",
    }
    engine.dispose()


def test_resume_skips_done_sessions_and_refresh_fetches_them_again(path):
    run(path, FakeOpenF1())
    first = rows(path, telemetry_store.stint_pace)
    fake = FakeOpenF1()

    resumed = run(path, fake)

    assert (resumed.sessions, resumed.already_done) == (0, 3)
    assert fake.paths == ["sessions"] * 2
    assert run(path, FakeOpenF1(), refresh=True).sessions == 3
    assert rows(path, telemetry_store.stint_pace) == first


def test_missing_data_is_recorded_as_an_empty_session(path):
    fake = FakeOpenF1([session(5, "Race", "2024-06-09"), session(6, "Practice 1", "2024-06-07")])

    report = run(path, fake)

    assert report.sessions == 2
    assert rows(path, telemetry_store.weather) == []
    assert rows(path, telemetry_store.driver_session) == []


def test_a_mid_season_number_change_uses_the_number_of_that_round(tmp_path):
    path = tmp_path / "history.sqlite"
    add_history(path, {(1, 1): "lando", (2, 1): "max", (2, 4): "lando", (2, 44): "lewis"})

    run(path, FakeOpenF1([session(QUALIFYING, "Qualifying", "2024-06-22")]))

    found = {r["driver_id"] for r in rows(path, telemetry_store.driver_session)}
    assert found == {"max", "lando", "lewis"}


def test_unknown_numbers_fall_back_to_the_acronym_and_others_are_counted(tmp_path):
    path = tmp_path / "history.sqlite"
    add_history(path, {(2, 1): "max", (2, 90): "lando", (2, 91): "lewis"})
    fake = FakeOpenF1(
        [session(QUALIFYING, "Qualifying", "2024-06-22")],
        drivers=[{"session_key": QUALIFYING, "driver_number": 4, "name_acronym": "NOR"}],
    )

    report = run(path, fake)

    found = {r["driver_id"] for r in rows(path, telemetry_store.driver_session)}
    assert found == {"max", "lando"}
    assert report.unmapped_drivers == 1
    assert fake.paths.count("drivers") == 1


def test_every_season_up_to_the_latest_race_is_requested(path):
    fake = FakeOpenF1([])

    run(path, fake)

    assert fake.paths == ["sessions"] * 2


def test_one_season_can_be_requested(path):
    fake = FakeOpenF1([])

    run(path, fake, season=2024)

    assert fake.paths == ["sessions"]


def test_progress_is_printed_every_fifty_sessions(path):
    lines = []
    many = [session(100 + n, "Race", "2024-06-09") for n in range(101)]

    run(path, FakeOpenF1(many), progress=lines.append)

    assert lines == [
        "telemetry progress: season=2024 sessions=50",
        "telemetry progress: season=2024 sessions=100",
    ]


def test_a_missing_store_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        run(tmp_path / "absent.sqlite", FakeOpenF1())


@pytest.mark.parametrize(
    ("day", "expected"),
    [(date(2024, 6, 7), 1), (date(2024, 6, 10), 1), (date(2024, 6, 11), None)],
)
def test_sessions_map_to_the_race_of_that_weekend(day, expected):
    assert find_round([(1, date(2024, 6, 9)), (2, date(2024, 6, 23))], day) == expected


def test_rebuilding_with_telemetry_keeps_earlier_aggregates(path):
    run(path, FakeOpenF1())
    before = rows(path, telemetry_store.driver_session)

    def rebuild():
        path.unlink()
        add_history(path)
        return "history"

    report, telemetry_report = backfill.run_backfill_with_telemetry(
        Settings(_env_file=None), path, rebuild, lambda settings, target: run(target, FakeOpenF1())
    )

    assert report == "history"
    assert telemetry_report.already_done == 3
    assert rows(path, telemetry_store.driver_session) == before
    assert [item.name for item in path.parent.iterdir() if item.suffix != ".db"] == [path.name]


def test_a_store_without_tyre_ages_fetches_only_practice_again(path):
    run(path, FakeOpenF1())
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as connection:
        for column in ("tyre_age_start", "tyre_age_end"):
            connection.execute(text(f"ALTER TABLE t_stint_pace DROP COLUMN {column}"))
    engine.dispose()

    def rebuild():
        path.unlink()
        add_history(path)
        return "history"

    _, report = backfill.run_backfill_with_telemetry(
        Settings(_env_file=None), path, rebuild, lambda settings, target: run(target, FakeOpenF1())
    )

    assert (report.sessions, report.already_done) == (1, 2)
    assert rows(path, telemetry_store.stint_pace)


def test_telemetry_command_prints_the_counts(path, monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "run_telemetry_backfill",
        lambda settings, target, season, refresh: run(
            target, FakeOpenF1(), season=season, refresh=refresh
        ),
    )

    code = cli.main(
        ["telemetry", "--store", str(path), "--season", "2024"], settings=Settings(_env_file=None)
    )

    assert code == 0
    assert re.fullmatch(
        r"sessions=3 already_done=0 unmapped_sessions=1 unmapped_drivers=0 "
        r"requests=9 seconds=\d+\n",
        capsys.readouterr().out,
    )


def test_backfill_command_can_add_telemetry(path, monkeypatch, capsys):
    history = backfill.BackfillReport(1, 2, 3, 0, "a" * 64)
    monkeypatch.setattr(cli, "run_backfill", lambda *arguments: history)
    monkeypatch.setattr(
        cli,
        "run_backfill_with_telemetry",
        lambda settings, target, build: (build(), TelemetryReport(sessions=7)),
    )

    code = cli.main(
        ["backfill", "--store", str(path), "--with-telemetry"], settings=Settings(_env_file=None)
    )

    assert code == 0
    assert "races=2" in capsys.readouterr().out
