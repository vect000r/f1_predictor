import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from datetime import date as calendar_date
from typing import Any

import httpx

from predictor.domain import SessionKind
from predictor.settings import Settings
from predictor.sources.http import ApiClient, RateLimiter, SourceResponseError, Window

SOURCE = "jolpica"
PAGE_SIZE = 100
SECOND_SECONDS = 1
HOUR_SECONDS = 3600
SESSION_KIND_ORDER = {kind: position for position, kind in enumerate(SessionKind)}

SESSION_KINDS_BY_KEY = {
    "Qualifying": SessionKind.QUALIFYING,
    "SprintQualifying": SessionKind.SPRINT_QUALIFYING,
    "SprintShootout": SessionKind.SPRINT_QUALIFYING,
    "Sprint": SessionKind.SPRINT,
}


@dataclass(frozen=True)
class JolpicaCircuit:
    id: str
    name: str
    locality: str | None
    country: str | None


@dataclass(frozen=True)
class JolpicaSession:
    kind: SessionKind
    starts_at: datetime | None


@dataclass(frozen=True)
class JolpicaRace:
    season: int
    round: int
    name: str
    circuit: JolpicaCircuit
    date: calendar_date
    starts_at: datetime | None
    sessions: tuple[JolpicaSession, ...]


@dataclass(frozen=True)
class JolpicaDriver:
    id: str
    code: str | None
    permanent_number: int | None
    given_name: str
    family_name: str
    nationality: str | None
    date_of_birth: str | None = None


@dataclass(frozen=True)
class JolpicaConstructor:
    id: str
    name: str
    nationality: str | None


@dataclass(frozen=True)
class JolpicaResult:
    season: int
    round: int
    driver: JolpicaDriver
    constructor: JolpicaConstructor
    car_number: int | None
    position: int | None
    position_text: str
    grid: int | None
    points: float
    status: str | None
    laps: int | None


@dataclass(frozen=True)
class JolpicaQualifying:
    season: int
    round: int
    driver: JolpicaDriver
    constructor: JolpicaConstructor
    car_number: int | None
    position: int | None
    q1: str | None
    q2: str | None
    q3: str | None


@dataclass(frozen=True)
class JolpicaPitStop:
    season: int
    round: int
    driver_id: str
    lap: int
    stop: int
    duration: str | None


@dataclass(frozen=True)
class JolpicaLapTiming:
    season: int
    round: int
    driver_id: str
    lap: int
    time: str | None


@dataclass(frozen=True)
class JolpicaDriverStanding:
    season: int
    round: int
    driver: JolpicaDriver
    constructor: JolpicaConstructor | None
    position: int | None
    points: float
    wins: int


@dataclass(frozen=True)
class JolpicaConstructorStanding:
    season: int
    round: int
    constructor: JolpicaConstructor
    position: int | None
    points: float
    wins: int


def require(data: Any, key: str) -> Any:
    try:
        return data[key]
    except (KeyError, TypeError, IndexError):
        raise SourceResponseError(SOURCE, f"{SOURCE} response is missing {key}") from None


def to_int(value: Any, key: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise SourceResponseError(SOURCE, f"{SOURCE} response has an invalid {key}") from None


def require_int(data: Any, key: str) -> int:
    return to_int(require(data, key), key)


def invalid_field(key: str) -> SourceResponseError:
    return SourceResponseError(SOURCE, f"{SOURCE} response has an invalid {key}")


def require_float(data: Any, key: str) -> float:
    value = require(data, key)
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise invalid_field(key) from None
    if isinstance(value, bool) or not math.isfinite(number):
        raise invalid_field(key)
    return number


def require_text(data: Any, key: str) -> str:
    value = require(data, key)
    if not isinstance(value, str):
        raise invalid_field(key)
    return value


def optional_text(data: Mapping[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise invalid_field(key)
    return value


def require_count(data: Any, key: str) -> int:
    value = require_int(data, key)
    if value < 0:
        raise SourceResponseError(SOURCE, f"{SOURCE} response has an invalid {key}")
    return value


def optional_int(data: Mapping[str, Any], key: str) -> int | None:
    value = data.get(key)
    return None if value is None else to_int(value, key)


def parse_starts_at(data: Mapping[str, Any]) -> datetime | None:
    time_text = data.get("time")
    if time_text is None:
        return None
    date_text = require(data, "date")
    try:
        parsed = datetime.fromisoformat(f"{date_text}T{time_text}")
    except ValueError:
        raise SourceResponseError(SOURCE, f"{SOURCE} response has an invalid date") from None
    return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def parse_race_date(data: Mapping[str, Any]) -> calendar_date:
    try:
        return calendar_date.fromisoformat(require(data, "date"))
    except (TypeError, ValueError):
        raise SourceResponseError(SOURCE, f"{SOURCE} response has an invalid date") from None


def parse_driver(data: Mapping[str, Any]) -> JolpicaDriver:
    return JolpicaDriver(
        id=require(data, "driverId"),
        code=data.get("code"),
        permanent_number=optional_int(data, "permanentNumber"),
        given_name=require(data, "givenName"),
        family_name=require(data, "familyName"),
        nationality=data.get("nationality"),
        date_of_birth=optional_text(data, "dateOfBirth"),
    )


def parse_constructor(data: Mapping[str, Any]) -> JolpicaConstructor:
    return JolpicaConstructor(
        id=require(data, "constructorId"),
        name=require(data, "name"),
        nationality=data.get("nationality"),
    )


def parse_result(race: Mapping[str, Any], row: Mapping[str, Any]) -> JolpicaResult:
    return JolpicaResult(
        season=require_int(race, "season"),
        round=require_int(race, "round"),
        driver=parse_driver(require(row, "Driver")),
        constructor=parse_constructor(require(row, "Constructor")),
        car_number=optional_int(row, "number"),
        position=optional_int(row, "position"),
        position_text=require_text(row, "positionText"),
        grid=optional_int(row, "grid"),
        points=require_float(row, "points"),
        status=row.get("status"),
        laps=optional_int(row, "laps"),
    )


def parse_qualifying(race: Mapping[str, Any], row: Mapping[str, Any]) -> JolpicaQualifying:
    return JolpicaQualifying(
        season=require_int(race, "season"),
        round=require_int(race, "round"),
        driver=parse_driver(require(row, "Driver")),
        constructor=parse_constructor(require(row, "Constructor")),
        car_number=optional_int(row, "number"),
        position=optional_int(row, "position"),
        q1=optional_text(row, "Q1"),
        q2=optional_text(row, "Q2"),
        q3=optional_text(row, "Q3"),
    )


def parse_pit_stop(race: Mapping[str, Any], row: Mapping[str, Any]) -> JolpicaPitStop:
    return JolpicaPitStop(
        season=require_int(race, "season"),
        round=require_int(race, "round"),
        driver_id=require_text(row, "driverId"),
        lap=require_int(row, "lap"),
        stop=require_int(row, "stop"),
        duration=optional_text(row, "duration"),
    )


def parse_lap(race: Mapping[str, Any], row: Mapping[str, Any]) -> list[JolpicaLapTiming]:
    season = require_int(race, "season")
    round_number = require_int(race, "round")
    lap = require_int(row, "number")
    return [
        JolpicaLapTiming(
            season=season,
            round=round_number,
            driver_id=require_text(timing, "driverId"),
            lap=lap,
            time=optional_text(timing, "time"),
        )
        for timing in require(row, "Timings")
    ]


def parse_driver_standing(
    standings_list: Mapping[str, Any], row: Mapping[str, Any]
) -> JolpicaDriverStanding:
    constructors = row.get("Constructors") or []
    return JolpicaDriverStanding(
        season=require_int(standings_list, "season"),
        round=require_int(standings_list, "round"),
        driver=parse_driver(require(row, "Driver")),
        constructor=parse_constructor(constructors[-1]) if constructors else None,
        position=optional_int(row, "position"),
        points=require_float(row, "points"),
        wins=require_int(row, "wins"),
    )


def parse_constructor_standing(
    standings_list: Mapping[str, Any], row: Mapping[str, Any]
) -> JolpicaConstructorStanding:
    return JolpicaConstructorStanding(
        season=require_int(standings_list, "season"),
        round=require_int(standings_list, "round"),
        constructor=parse_constructor(require(row, "Constructor")),
        position=optional_int(row, "position"),
        points=require_float(row, "points"),
        wins=require_int(row, "wins"),
    )


def merge_races[Row](
    races: Sequence[Mapping[str, Any]],
    rows_key: str,
    parse_row: Callable[[Mapping[str, Any], Mapping[str, Any]], Row],
) -> list[Row]:
    grouped: dict[tuple[int, int], list[Row]] = {}
    for race in races:
        key = (require_int(race, "season"), require_int(race, "round"))
        grouped.setdefault(key, []).extend(parse_row(race, row) for row in require(race, rows_key))
    return [row for rows in grouped.values() for row in rows]


def race_row_counter(rows_key: str) -> Callable[[list[Any]], int]:
    def count(races: list[Any]) -> int:
        return sum(len(race[rows_key]) for race in races)

    return count


def count_timings(races: list[Any]) -> int:
    return sum(len(lap["Timings"]) for race in races for lap in race["Laps"])


def parse_circuit(data: Mapping[str, Any]) -> JolpicaCircuit:
    location = require(data, "Location")
    return JolpicaCircuit(
        id=require(data, "circuitId"),
        name=require(data, "circuitName"),
        locality=location.get("locality"),
        country=location.get("country"),
    )


def session_sort_key(session: JolpicaSession) -> tuple[bool, float, int]:
    timestamp = session.starts_at.timestamp() if session.starts_at else 0.0
    return (session.starts_at is None, timestamp, SESSION_KIND_ORDER[session.kind])


def parse_sessions(
    data: Mapping[str, Any], race_starts_at: datetime | None
) -> tuple[JolpicaSession, ...]:
    sessions = {
        kind: JolpicaSession(kind, parse_starts_at(data[key]))
        for key, kind in SESSION_KINDS_BY_KEY.items()
        if key in data
    }
    sessions[SessionKind.RACE] = JolpicaSession(SessionKind.RACE, race_starts_at)
    return tuple(sorted(sessions.values(), key=session_sort_key))


def parse_race(data: Mapping[str, Any]) -> JolpicaRace:
    starts_at = parse_starts_at(data)
    return JolpicaRace(
        season=require_int(data, "season"),
        round=require_int(data, "round"),
        name=require(data, "raceName"),
        circuit=parse_circuit(require(data, "Circuit")),
        date=parse_race_date(data),
        starts_at=starts_at,
        sessions=parse_sessions(data, starts_at),
    )


def unexpected_body(path: str) -> SourceResponseError:
    return SourceResponseError(SOURCE, f"{SOURCE} returned an unexpected body for {path}")


class JolpicaClient:
    def __init__(self, api: ApiClient, page_size: int = PAGE_SIZE) -> None:
        self._api = api
        self._page_size = page_size

    def close(self) -> None:
        self._api.close()

    def current_schedule(self) -> list[JolpicaRace]:
        return self._schedule("current")

    def schedule(self, season: int) -> list[JolpicaRace]:
        return self._schedule(str(season))

    def race_results(self, season: int, round_number: int | None = None) -> list[JolpicaResult]:
        return self._results(season, round_number, "results", "Results")

    def sprint_results(self, season: int, round_number: int | None = None) -> list[JolpicaResult]:
        return self._results(season, round_number, "sprint", "SprintResults")

    def qualifying(self, season: int, round_number: int | None = None) -> list[JolpicaQualifying]:
        return self._race_rows(
            season, round_number, "qualifying", "QualifyingResults", parse_qualifying
        )

    def pit_stops(self, season: int, round_number: int) -> list[JolpicaPitStop]:
        return self._race_rows(season, round_number, "pitstops", "PitStops", parse_pit_stop)

    def laps(self, season: int, round_number: int) -> list[JolpicaLapTiming]:
        laps = self._race_rows(
            season, round_number, "laps", "Laps", parse_lap, row_counter=count_timings
        )
        return [timing for timings in laps for timing in timings]

    def driver_standings(self, season: int, round_number: int) -> list[JolpicaDriverStanding]:
        return self._standings(
            season, round_number, "driverstandings", "DriverStandings", parse_driver_standing
        )

    def constructor_standings(
        self, season: int, round_number: int
    ) -> list[JolpicaConstructorStanding]:
        return self._standings(
            season,
            round_number,
            "constructorstandings",
            "ConstructorStandings",
            parse_constructor_standing,
        )

    def fetch_all(
        self,
        path: str,
        table_key: str,
        list_key: str,
        row_counter: Callable[[list[Any]], int] = len,
    ) -> list[Mapping[str, Any]]:
        rows: list[Mapping[str, Any]] = []
        offset = 0
        while True:
            payload = self._api.get_json(path, {"limit": self._page_size, "offset": offset})
            if payload is None:
                return rows
            metadata = require(payload, "MRData")
            reported_offset = require_count(metadata, "offset")
            reported_limit = require_count(metadata, "limit")
            total = require_count(metadata, "total")
            if reported_offset != offset:
                raise SourceResponseError(
                    SOURCE, f"{SOURCE} returned an unexpected offset for {path}"
                )
            page = require(require(metadata, table_key), list_key)
            rows.extend(page)
            offset = reported_offset + reported_limit
            if offset >= total:
                return rows
            if reported_limit == 0:
                raise SourceResponseError(SOURCE, f"{SOURCE} returned a limit of 0 for {path}")
            if self._count_rows(path, page, row_counter) != reported_limit:
                raise SourceResponseError(
                    SOURCE, f"{SOURCE} returned rows that don't match its limit for {path}"
                )

    def fetch_parsed[Row](
        self,
        path: str,
        table_key: str,
        list_key: str,
        parse: Callable[[Mapping[str, Any]], Row],
    ) -> list[Row]:
        rows = self.fetch_all(path, table_key, list_key)
        try:
            return [parse(row) for row in rows]
        except (AttributeError, KeyError, TypeError, ValueError):
            raise unexpected_body(path) from None

    @staticmethod
    def _count_rows(path: str, page: list[Any], row_counter: Callable[[list[Any]], int]) -> int:
        try:
            return row_counter(page)
        except (AttributeError, KeyError, TypeError, ValueError):
            raise unexpected_body(path) from None

    def _results(
        self, season: int, round_number: int | None, endpoint: str, rows_key: str
    ) -> list[JolpicaResult]:
        return self._race_rows(season, round_number, endpoint, rows_key, parse_result)

    def _race_rows[Row](
        self,
        season: int,
        round_number: int | None,
        endpoint: str,
        rows_key: str,
        parse_row: Callable[[Mapping[str, Any], Mapping[str, Any]], Row],
        table_key: str = "RaceTable",
        list_key: str = "Races",
        row_counter: Callable[[list[Any]], int] | None = None,
    ) -> list[Row]:
        scope = str(season) if round_number is None else f"{season}/{round_number}"
        path = f"{scope}/{endpoint}/"
        counter = row_counter or race_row_counter(rows_key)
        races = self.fetch_all(path, table_key, list_key, counter)
        try:
            return merge_races(races, rows_key, parse_row)
        except (AttributeError, KeyError, TypeError, ValueError):
            raise unexpected_body(path) from None

    def _standings[Row](
        self,
        season: int,
        round_number: int,
        endpoint: str,
        rows_key: str,
        parse_row: Callable[[Mapping[str, Any], Mapping[str, Any]], Row],
    ) -> list[Row]:
        return self._race_rows(
            season,
            round_number,
            endpoint,
            rows_key,
            parse_row,
            table_key="StandingsTable",
            list_key="StandingsLists",
        )

    def _schedule(self, season_segment: str) -> list[JolpicaRace]:
        return self.fetch_parsed(f"{season_segment}/races/", "RaceTable", "Races", parse_race)


def create_jolpica_client(
    settings: Settings, transport: httpx.BaseTransport | None = None
) -> JolpicaClient:
    rate_limiter = RateLimiter(
        [
            Window(settings.jolpica_max_per_second, SECOND_SECONDS),
            Window(settings.jolpica_max_per_hour, HOUR_SECONDS),
        ]
    )
    api = ApiClient(
        source=SOURCE,
        base_url=settings.jolpica_base_url,
        user_agent=settings.user_agent,
        timeout=settings.http_timeout_seconds,
        max_attempts=settings.http_max_attempts,
        rate_limiter=rate_limiter,
        transport=transport,
    )
    return JolpicaClient(api)
