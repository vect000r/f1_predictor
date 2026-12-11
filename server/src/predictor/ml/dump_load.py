import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date
from statistics import median
from typing import Any

from sqlalchemy import Connection

from predictor.ml import store
from predictor.ml.dump import DumpError, read_table

CLEAN_LAP_LIMIT = 1.07

RACE_TYPES = {"R": store.SESSION_RACE, "SR": store.SESSION_SPRINT}
QUALIFYING_TYPE_RANKS = {"Q3": 6, "Q2": 5, "Q1": 4, "QA": 3, "QB": 2, "QO": 1}
IGNORED_TYPES = frozenset({"FP1", "FP2", "FP3", "PQ", "SQ1", "SQ2", "SQ3"})

STATUS_FINISHED = "0"
STATUS_LAPPED = "1"
STATUS_CLASSES = {
    "10": store.DNF,
    "11": store.DNF,
    "20": store.DSQ,
    "30": store.DNS,
    "40": store.DNQ,
    "41": store.DNQ,
}

SESSION_ENTRY_COLUMNS = (
    "id grid is_classified laps_completed points position round_entry_id session_id status"
)

RaceKey = tuple[int, int]


@dataclass(frozen=True)
class LapStats:
    laps: int
    median_ms: int
    clean_median_ms: int | None
    best_ms: int


@dataclass(frozen=True)
class RaceLap:
    race: RaceKey
    driver_id: str
    number: int | None
    time_ms: int
    pit_in: bool


@dataclass(frozen=True)
class RoundEntry:
    race: RaceKey
    driver_id: str
    constructor_id: str
    car_number: int | None


@dataclass
class QualifyingEntry:
    constructor_id: str
    car_number: int | None
    rank: tuple[int, int]
    position: int | None
    status_class: str
    laps: int | None
    best_ms: int | None = None


@dataclass
class DumpRows:
    rounds: dict[str, dict[str, Any]] = field(default_factory=dict)
    sessions: dict[str, tuple[str, str, int]] = field(default_factory=dict)
    round_entries: dict[str, RoundEntry] = field(default_factory=dict)
    race_entries: dict[tuple[RaceKey, str, str], dict[str, Any]] = field(default_factory=dict)
    qualifying: dict[tuple[RaceKey, str], QualifyingEntry] = field(default_factory=dict)
    race_session_entries: dict[str, RoundEntry] = field(default_factory=dict)
    qualifying_session_entries: dict[str, RoundEntry] = field(default_factory=dict)
    skipped: Counter = field(default_factory=Counter)


def optional_int(value: str) -> int | None:
    return int(value) if value else None


def parse_duration_ms(text: str | None) -> int | None:
    if not text:
        return None
    seconds = 0.0
    try:
        for part in text.split(":"):
            seconds = seconds * 60 + float(part)
    except ValueError:
        return None
    return round(seconds * 1000) if seconds > 0 else None


def classify_status(status: str, classified: bool) -> str | None:
    if status == STATUS_FINISHED:
        return store.FINISHED if classified else store.DNF
    if status == STATUS_LAPPED:
        return store.LAPPED if classified else store.DNF
    if status in STATUS_CLASSES:
        return STATUS_CLASSES[status]
    return None if classified else store.DNF


def lap_stats(laps: Iterable[tuple[int | None, int, bool]]) -> LapStats:
    rows = list(laps)
    times = [time_ms for _, time_ms, _ in rows]
    typical = median(times)
    pit_in = {number for number, _, is_pit_in in rows if is_pit_in and number is not None}
    pit_laps = pit_in | {number + 1 for number in pit_in}
    clean = [
        time_ms
        for number, time_ms, _ in rows
        if number != 1 and number not in pit_laps and time_ms <= typical * CLEAN_LAP_LIMIT
    ]
    return LapStats(
        laps=len(times),
        median_ms=round(typical),
        clean_median_ms=round(median(clean)) if clean else None,
        best_ms=min(times),
    )


def aggregate_race_laps(laps: Iterable[RaceLap]) -> Iterator[tuple[RaceKey, str, LapStats]]:
    current: RaceKey | None = None
    buffer: dict[str, list[tuple[int | None, int, bool]]] = {}
    finished: set[RaceKey] = set()

    def flush() -> Iterator[tuple[RaceKey, str, LapStats]]:
        for driver_id, rows in buffer.items():
            yield current, driver_id, lap_stats(rows)
        buffer.clear()

    for lap in laps:
        if lap.race != current:
            if lap.race in finished:
                raise DumpError("race laps are not grouped by race")
            yield from flush()
            if current is not None:
                finished.add(current)
            current = lap.race
        buffer.setdefault(lap.driver_id, []).append((lap.number, lap.time_ms, lap.pit_in))
    yield from flush()


def load_rounds(archive: zipfile.ZipFile, start_season: int, rows: DumpRows) -> None:
    seasons = {row["id"]: int(row["year"]) for row in read_table(archive, "season", ("id", "year"))}
    circuits = {
        row["id"]: row["reference"] for row in read_table(archive, "circuit", ("id", "reference"))
    }
    columns = ("id", "circuit_id", "date", "is_cancelled", "name", "number", "season_id")
    for row in read_table(archive, "round", columns):
        season = seasons[row["season_id"]]
        if season < start_season or row["is_cancelled"] == "t" or not row["number"]:
            continue
        rows.rounds[row["id"]] = {
            "season": season,
            "round": int(row["number"]),
            "date": date.fromisoformat(row["date"]),
            "name": row["name"],
            "circuit_id": circuits[row["circuit_id"]],
            "has_sprint": False,
        }


def load_people(archive: zipfile.ZipFile) -> tuple[dict[str, dict], dict[str, dict]]:
    columns = ("id", "abbreviation", "date_of_birth", "forename", "reference", "surname")
    drivers = {
        row["id"]: {
            "id": row["reference"],
            "code": row["abbreviation"] or None,
            "given_name": row["forename"],
            "family_name": row["surname"],
            "date_of_birth": date.fromisoformat(row["date_of_birth"])
            if row["date_of_birth"]
            else None,
        }
        for row in read_table(archive, "driver", columns)
    }
    teams = {
        row["id"]: {"id": row["reference"], "name": row["name"]}
        for row in read_table(archive, "team", ("id", "name", "reference"))
    }
    return drivers, teams


def load_round_entries(
    archive: zipfile.ZipFile,
    drivers: dict[str, dict],
    teams: dict[str, dict],
    rows: DumpRows,
) -> None:
    pairs = {
        row["id"]: (drivers[row["driver_id"]]["id"], teams[row["team_id"]]["id"])
        for row in read_table(archive, "teamdriver", ("id", "driver_id", "team_id"))
    }
    columns = ("id", "car_number", "round_id", "team_driver_id")
    for row in read_table(archive, "roundentry", columns):
        round_row = rows.rounds.get(row["round_id"])
        if round_row is None:
            continue
        if row["team_driver_id"] not in pairs:
            rows.skipped["round_entry"] += 1
            continue
        driver_id, constructor_id = pairs[row["team_driver_id"]]
        rows.round_entries[row["id"]] = RoundEntry(
            race=(round_row["season"], round_row["round"]),
            driver_id=driver_id,
            constructor_id=constructor_id,
            car_number=optional_int(row["car_number"]),
        )


def load_sessions(archive: zipfile.ZipFile, rows: DumpRows) -> None:
    columns = ("id", "is_cancelled", "number", "round_id", "type")
    for row in read_table(archive, "session", columns):
        if row["round_id"] not in rows.rounds or row["is_cancelled"] == "t":
            continue
        number = optional_int(row["number"]) or 0
        rows.sessions[row["id"]] = (row["round_id"], row["type"], number)
        if row["type"] == "SR":
            rows.rounds[row["round_id"]]["has_sprint"] = True


def load_session_entries(archive: zipfile.ZipFile, rows: DumpRows) -> None:
    columns = SESSION_ENTRY_COLUMNS.split()
    for row in read_table(archive, "sessionentry", columns):
        session = rows.sessions.get(row["session_id"])
        if session is None:
            continue
        _, session_type, number = session
        if session_type in IGNORED_TYPES:
            continue
        entry = rows.round_entries.get(row["round_entry_id"])
        if entry is None:
            rows.skipped["session_entry"] += 1
        elif session_type in RACE_TYPES:
            add_race_entry(rows, row, entry, RACE_TYPES[session_type])
        elif session_type in QUALIFYING_TYPE_RANKS:
            rank = (QUALIFYING_TYPE_RANKS[session_type], -number)
            add_qualifying_entry(rows, row, entry, rank)
        else:
            rows.skipped["session_type"] += 1


def add_race_entry(rows: DumpRows, row: dict[str, str], entry: RoundEntry, session: str) -> None:
    status_class = classify_status(row["status"], row["is_classified"] == "t")
    key = (entry.race, session, entry.driver_id)
    if status_class is None:
        rows.skipped["status"] += 1
        return
    if key in rows.race_entries:
        rows.skipped["duplicate"] += 1
        return
    season, round_number = entry.race
    rows.race_entries[key] = {
        "season": season,
        "round": round_number,
        "session": session,
        "driver_id": entry.driver_id,
        "constructor_id": entry.constructor_id,
        "car_number": entry.car_number,
        "grid": optional_int(row["grid"]),
        "position": optional_int(row["position"]),
        "status_class": status_class,
        "laps": optional_int(row["laps_completed"]),
        "points": float(row["points"] or 0),
        "q_best_ms": None,
    }
    if session == store.SESSION_RACE:
        rows.race_session_entries[row["id"]] = entry


def add_qualifying_entry(
    rows: DumpRows, row: dict[str, str], entry: RoundEntry, rank: tuple[int, int]
) -> None:
    status = row["status"]
    classified = row["is_classified"] != "f"
    status_class = classify_status(status, classified) if status else store.FINISHED
    if status_class is None:
        rows.skipped["status"] += 1
        return
    rows.qualifying_session_entries[row["id"]] = entry
    key = (entry.race, entry.driver_id)
    known = rows.qualifying.get(key)
    if known is None or rank > known.rank:
        rows.qualifying[key] = QualifyingEntry(
            constructor_id=entry.constructor_id,
            car_number=entry.car_number,
            rank=rank,
            position=optional_int(row["position"]),
            status_class=status_class,
            laps=optional_int(row["laps_completed"]),
        )


def load_pit_stops(archive: zipfile.ZipFile, rows: DumpRows) -> tuple[set[str], list[dict]]:
    pit_laps: set[str] = set()
    totals: dict[tuple[RaceKey, str], list[int]] = {}
    for row in read_table(archive, "pitstop", ("duration", "lap_id", "session_entry_id")):
        entry = rows.race_session_entries.get(row["session_entry_id"])
        if entry is None:
            continue
        pit_laps.add(row["lap_id"])
        duration = parse_duration_ms(row["duration"])
        if duration is not None:
            totals.setdefault((entry.race, entry.driver_id), []).append(duration)
    stats = [
        {
            "season": season,
            "round": round_number,
            "driver_id": driver_id,
            "stops": len(durations),
            "total_ms": sum(durations),
        }
        for ((season, round_number), driver_id), durations in totals.items()
    ]
    return pit_laps, stats


def read_race_laps(
    archive: zipfile.ZipFile, pit_laps: set[str], rows: DumpRows
) -> Iterator[RaceLap]:
    columns = ("id", "is_deleted", "number", "session_entry_id", "time")
    for row in read_table(archive, "lap", columns):
        if row["is_deleted"] == "t":
            continue
        time_ms = parse_duration_ms(row["time"])
        if time_ms is None:
            continue
        if entry := rows.race_session_entries.get(row["session_entry_id"]):
            yield RaceLap(
                race=entry.race,
                driver_id=entry.driver_id,
                number=optional_int(row["number"]),
                time_ms=time_ms,
                pit_in=row["id"] in pit_laps,
            )
        elif entry := rows.qualifying_session_entries.get(row["session_entry_id"]):
            qualifying = rows.qualifying[(entry.race, entry.driver_id)]
            if qualifying.best_ms is None or time_ms < qualifying.best_ms:
                qualifying.best_ms = time_ms


def qualifying_rows(rows: DumpRows) -> Iterator[dict[str, Any]]:
    for ((season, round_number), driver_id), entry in rows.qualifying.items():
        yield {
            "season": season,
            "round": round_number,
            "session": store.SESSION_QUALIFYING,
            "driver_id": driver_id,
            "constructor_id": entry.constructor_id,
            "car_number": entry.car_number,
            "grid": None,
            "position": entry.position,
            "status_class": entry.status_class,
            "laps": entry.laps,
            "points": None,
            "q_best_ms": entry.best_ms,
        }


def load_dump(archive: zipfile.ZipFile, connection: Connection, start_season: int) -> int:
    rows = DumpRows()
    load_rounds(archive, start_season, rows)
    drivers, teams = load_people(archive)
    load_round_entries(archive, drivers, teams, rows)
    load_sessions(archive, rows)
    load_session_entries(archive, rows)
    pit_laps, pit_rows = load_pit_stops(archive, rows)
    laps = read_race_laps(archive, pit_laps, rows)
    for (season, round_number), driver_id, stats in aggregate_race_laps(laps):
        row = {"season": season, "round": round_number, "driver_id": driver_id, **vars(stats)}
        connection.execute(store.lap_stats.insert(), row)
    entry_rows = [*rows.race_entries.values(), *qualifying_rows(rows)]
    raced = {(row["season"], row["round"]) for row in entry_rows}
    driver_ids = {row["driver_id"] for row in entry_rows}
    constructor_ids = {row["constructor_id"] for row in entry_rows}
    store.insert_rows(
        connection,
        store.races,
        (row for row in rows.rounds.values() if (row["season"], row["round"]) in raced),
    )
    store.insert_rows(
        connection, store.drivers, (row for row in drivers.values() if row["id"] in driver_ids)
    )
    store.insert_rows(
        connection,
        store.constructors,
        (row for row in teams.values() if row["id"] in constructor_ids),
    )
    store.insert_rows(connection, store.entries, entry_rows)
    store.insert_rows(connection, store.pit_stats, pit_rows)
    return rows.skipped.total()
