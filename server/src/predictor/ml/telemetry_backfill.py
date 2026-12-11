import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import Connection, func, select

from predictor.ml import store, telemetry_store
from predictor.model import telemetry
from predictor.settings import Settings
from predictor.sources.openf1 import (
    OpenF1Client,
    OpenF1Session,
    OpenF1SessionType,
    create_openf1_client,
)

OPENF1_FIRST_SEASON = 2023
SETTLE_TIME = timedelta(minutes=30)
DAYS_FROM_SESSION_TO_RACE = range(-1, 5)
PROGRESS_EVERY = 50
PRACTICE_TYPES = frozenset(
    {OpenF1SessionType.PRACTICE_1, OpenF1SessionType.PRACTICE_2, OpenF1SessionType.PRACTICE_3}
)
QUALIFYING_TYPES = frozenset({OpenF1SessionType.QUALIFYING, OpenF1SessionType.SPRINT_QUALIFYING})


@dataclass
class TelemetryReport:
    sessions: int = 0
    already_done: int = 0
    unmapped_sessions: int = 0
    unmapped_drivers: int = 0
    requests: int = 0
    seconds: float = 0.0

    def summary(self) -> str:
        return (
            f"sessions={self.sessions} already_done={self.already_done} "
            f"unmapped_sessions={self.unmapped_sessions} "
            f"unmapped_drivers={self.unmapped_drivers} "
            f"requests={self.requests} seconds={self.seconds:.0f}"
        )


class DriverIndex:
    def __init__(self, connection: Connection, season: int, round_number: int) -> None:
        entries, drivers = store.entries, store.drivers
        rows = connection.execute(
            select(entries.c.round, entries.c.car_number, entries.c.driver_id, drivers.c.code)
            .join_from(entries, drivers, entries.c.driver_id == drivers.c.id, isouter=True)
            .where(entries.c.season == season)
        )
        self._round_numbers: dict[int, set[str]] = defaultdict(set)
        self._season_numbers: dict[int, set[str]] = defaultdict(set)
        self._codes: dict[str, set[str]] = defaultdict(set)
        for entry_round, number, driver_id, code in rows:
            if number is not None:
                self._season_numbers[number].add(driver_id)
                if entry_round == round_number:
                    self._round_numbers[number].add(driver_id)
            if code:
                self._codes[code].add(driver_id)

    def by_number(self, number: int) -> str | None:
        return _only(self._round_numbers.get(number) or self._season_numbers.get(number))

    def by_code(self, code: str | None) -> str | None:
        return _only(self._codes.get(code)) if code else None


def _only(candidates: set[str] | None) -> str | None:
    return next(iter(candidates)) if candidates and len(candidates) == 1 else None


def find_round(races: Iterable[tuple[int, date]], session_date: date) -> int | None:
    matches = [
        (abs((race_date - session_date).days), round_number)
        for round_number, race_date in races
        if (race_date - session_date).days in DAYS_FROM_SESSION_TO_RACE
    ]
    return min(matches)[1] if matches else None


class TelemetryBackfill:
    def __init__(self, client: OpenF1Client, report: TelemetryReport) -> None:
        self._client = client
        self._report = report

    def fetch[Row](self, endpoint: Callable[[int], list[Row]], key: int) -> list[Row]:
        self._report.requests += 1
        return endpoint(key)

    def sessions(self, season: int) -> list[OpenF1Session]:
        return self.fetch(self._client.sessions, season)

    def aggregate(
        self, connection: Connection, session: OpenF1Session, round_number: int
    ) -> dict[Any, list[dict[str, Any]]]:
        key, kind = session.session_key, session.session_type
        if kind in PRACTICE_TYPES:
            return self._practice(connection, session, round_number)
        if kind in QUALIFYING_TYPES:
            return self._qualifying(connection, session, round_number)
        summary = telemetry.weather_summary(
            self.fetch(self._client.weather, key), self.fetch(self._client.stints, key)
        )
        rows = [{"session_key": key, **asdict(summary)}] if summary else []
        return {telemetry_store.weather: rows}

    def _practice(
        self, connection: Connection, session: OpenF1Session, round_number: int
    ) -> dict[Any, list[dict[str, Any]]]:
        key = session.session_key
        laps = self.fetch(self._client.laps, key)
        stints = self.fetch(self._client.stints, key)
        periods = telemetry.interruptions(self.fetch(self._client.race_control, key))
        paces = telemetry.stint_paces(laps, stints, periods)
        runs = telemetry.long_runs(paces)
        ids = self._driver_ids(connection, session, round_number, runs)
        return {
            telemetry_store.driver_session: [
                {
                    "session_key": key,
                    "driver_id": ids[number],
                    "long_run_pace_ms": run.pace_ms,
                    "long_run_deg_ms": run.deg_ms,
                }
                for number, run in runs.items()
                if number in ids
            ],
            telemetry_store.stint_pace: [
                {
                    "session_key": key,
                    "driver_id": ids[pace.driver_number],
                    "compound": pace.compound,
                    "laps": pace.laps,
                    "intercept_ms": pace.intercept_ms,
                    "slope_ms_per_lap": pace.slope_ms_per_lap,
                }
                for pace in paces
                if pace.driver_number in ids
            ],
        }

    def _qualifying(
        self, connection: Connection, session: OpenF1Session, round_number: int
    ) -> dict[Any, list[dict[str, Any]]]:
        key = session.session_key
        laps = self.fetch(self._client.laps, key)
        periods = telemetry.interruptions(self.fetch(self._client.race_control, key))
        best = telemetry.best_times(laps, periods)
        ids = self._driver_ids(connection, session, round_number, best)
        return {
            telemetry_store.driver_session: [
                {"session_key": key, "driver_id": ids[number], **asdict(times)}
                for number, times in best.items()
                if number in ids
            ]
        }

    def _driver_ids(
        self,
        connection: Connection,
        session: OpenF1Session,
        round_number: int,
        numbers: Iterable[int],
    ) -> dict[int, str]:
        index = DriverIndex(connection, session.year, round_number)
        found = {number: index.by_number(number) for number in numbers}
        if None in found.values():
            codes = {
                driver.driver_number: driver.name_acronym
                for driver in self.fetch(self._client.drivers, session.session_key)
            }
            found = {
                number: driver_id or index.by_code(codes.get(number))
                for number, driver_id in found.items()
            }
        ids = {number: driver_id for number, driver_id in found.items() if driver_id}
        self._report.unmapped_drivers += len(found) - len(ids)
        return ids


def utc_now() -> datetime:
    return datetime.now(UTC)


def run_telemetry_backfill(
    settings: Settings,
    store_path: Path,
    season: int | None = None,
    refresh: bool = False,
    transport: httpx.BaseTransport | None = None,
    clock: Callable[[], datetime] = utc_now,
    progress: Callable[[str], None] = print,
) -> TelemetryReport:
    if not store_path.is_file():
        raise FileNotFoundError("run the backfill command first")
    started = time.monotonic()
    report = TelemetryReport()
    engine = telemetry_store.open_store(store_path)
    client = create_openf1_client(settings, transport)
    try:
        backfill = TelemetryBackfill(client, report)
        with engine.connect() as connection:
            latest = connection.scalar(select(func.max(store.races.c.season)))
            done = set() if refresh else telemetry_store.done_session_keys(connection)
        every_season = range(OPENF1_FIRST_SEASON, (latest or 0) + 1)
        seasons = every_season if season is None else [season]
        for year in seasons:
            with engine.connect() as connection:
                races = connection.execute(
                    select(store.races.c.round, store.races.c.date).where(
                        store.races.c.season == year
                    )
                ).all()
            for session in sorted(backfill.sessions(year), key=lambda item: item.date_start):
                if (
                    session.session_type is None
                    or session.is_cancelled
                    or session.date_end > clock() - SETTLE_TIME
                ):
                    continue
                if session.session_key in done:
                    report.already_done += 1
                    continue
                round_number = find_round(races, session.date_start.date())
                if round_number is None:
                    report.unmapped_sessions += 1
                    continue
                with engine.begin() as connection:
                    rows = backfill.aggregate(connection, session, round_number)
                    session_row = {
                        "session_key": session.session_key,
                        "season": year,
                        "round": round_number,
                        "session_type": session.session_type.value,
                        "date_start": session.date_start.isoformat(),
                    }
                    telemetry_store.replace_session(connection, session_row, rows)
                report.sessions += 1
                if report.sessions % PROGRESS_EVERY == 0:
                    progress(f"telemetry progress: season={year} sessions={report.sessions}")
    finally:
        client.close()
        engine.dispose()
    report.seconds = time.monotonic() - started
    return report
