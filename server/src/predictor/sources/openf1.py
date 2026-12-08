from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from predictor.domain import SessionKind
from predictor.settings import Settings
from predictor.sources.http import ApiClient, RateLimiter, SourceResponseError, Window

SOURCE_NAME = "openf1"
SESSION_KINDS = {
    "Race": SessionKind.RACE,
    "Qualifying": SessionKind.QUALIFYING,
    "Sprint": SessionKind.SPRINT,
    "Sprint Qualifying": SessionKind.SPRINT_QUALIFYING,
    "Sprint Shootout": SessionKind.SPRINT_QUALIFYING,
}
MILLISECONDS_PER_MINUTE = 60_000


@dataclass(frozen=True)
class OpenF1Meeting:
    meeting_key: int
    name: str
    country_name: str | None
    date_start: datetime
    is_cancelled: bool


@dataclass(frozen=True)
class OpenF1Session:
    session_key: int
    meeting_key: int
    kind: SessionKind | None
    date_start: datetime
    date_end: datetime
    year: int
    country_name: str | None
    circuit_short_name: str | None
    is_cancelled: bool


@dataclass(frozen=True)
class OpenF1SessionResult:
    session_key: int
    driver_number: int
    position: int | None
    points: float
    laps: int | None
    dnf: bool
    dns: bool
    dsq: bool
    durations: tuple[float | None, ...]


@dataclass(frozen=True)
class OpenF1Driver:
    session_key: int
    driver_number: int
    name_acronym: str | None
    first_name: str | None
    last_name: str | None
    team_name: str | None


def session_kind(session_name: str | None) -> SessionKind | None:
    return SESSION_KINDS.get(session_name) if session_name else None


def parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_lap_time(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    minutes, remainder = divmod(round(seconds * 1000), MILLISECONDS_PER_MINUTE)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{minutes}:{whole_seconds:02d}.{milliseconds:03d}"


def _wrong_type(key: str, expected: str) -> SourceResponseError:
    return SourceResponseError(SOURCE_NAME, f"{SOURCE_NAME} field {key} must be {expected}")


def _optional_str(row: Mapping[str, Any], key: str) -> str | None:
    value = row.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise _wrong_type(key, "a string")
    return value


def _str(row: Mapping[str, Any], key: str) -> str:
    value = _optional_str(row, key)
    if value is None:
        raise _wrong_type(key, "a string")
    return value


def _optional_int(row: Mapping[str, Any], key: str) -> int | None:
    value = row.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise _wrong_type(key, "an integer")
    return value


def _int(row: Mapping[str, Any], key: str) -> int:
    value = _optional_int(row, key)
    if value is None:
        raise _wrong_type(key, "an integer")
    return value


def _bool(row: Mapping[str, Any], key: str) -> bool:
    value = row.get(key)
    if value is None:
        return False
    if not isinstance(value, bool):
        raise _wrong_type(key, "a boolean")
    return value


def _number(value: Any, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise _wrong_type(key, "a number")
    return float(value)


def _points(row: Mapping[str, Any]) -> float:
    value = row.get("points")
    return 0.0 if value is None else _number(value, "points")


def _durations(row: Mapping[str, Any]) -> tuple[float | None, ...]:
    value = row.get("duration")
    if not isinstance(value, list):
        return ()
    return tuple(None if entry is None else _number(entry, "duration") for entry in value)


def parse_meeting(row: Mapping[str, Any]) -> OpenF1Meeting:
    return OpenF1Meeting(
        meeting_key=_int(row, "meeting_key"),
        name=_str(row, "meeting_name"),
        country_name=_optional_str(row, "country_name"),
        date_start=parse_datetime(_str(row, "date_start")),
        is_cancelled=_bool(row, "is_cancelled"),
    )


def parse_session(row: Mapping[str, Any]) -> OpenF1Session:
    return OpenF1Session(
        session_key=_int(row, "session_key"),
        meeting_key=_int(row, "meeting_key"),
        kind=session_kind(_optional_str(row, "session_name")),
        date_start=parse_datetime(_str(row, "date_start")),
        date_end=parse_datetime(_str(row, "date_end")),
        year=_int(row, "year"),
        country_name=_optional_str(row, "country_name"),
        circuit_short_name=_optional_str(row, "circuit_short_name"),
        is_cancelled=_bool(row, "is_cancelled"),
    )


def parse_session_result(row: Mapping[str, Any]) -> OpenF1SessionResult:
    return OpenF1SessionResult(
        session_key=_int(row, "session_key"),
        driver_number=_int(row, "driver_number"),
        position=_optional_int(row, "position"),
        points=_points(row),
        laps=_optional_int(row, "number_of_laps"),
        dnf=_bool(row, "dnf"),
        dns=_bool(row, "dns"),
        dsq=_bool(row, "dsq"),
        durations=_durations(row),
    )


def parse_driver(row: Mapping[str, Any]) -> OpenF1Driver:
    return OpenF1Driver(
        session_key=_int(row, "session_key"),
        driver_number=_int(row, "driver_number"),
        name_acronym=_optional_str(row, "name_acronym"),
        first_name=_optional_str(row, "first_name"),
        last_name=_optional_str(row, "last_name"),
        team_name=_optional_str(row, "team_name"),
    )


def _unexpected_body(path: str) -> SourceResponseError:
    return SourceResponseError(SOURCE_NAME, f"{SOURCE_NAME} returned an unexpected body for {path}")


class OpenF1Client:
    def __init__(self, api: ApiClient) -> None:
        self._api = api

    def close(self) -> None:
        self._api.close()

    def meetings(self, year: int) -> list[OpenF1Meeting]:
        return self._fetch_rows("/meetings", {"year": year}, parse_meeting)

    def sessions(self, year: int) -> list[OpenF1Session]:
        return self._fetch_rows("/sessions", {"year": year}, parse_session)

    def session_results(self, session_key: int) -> list[OpenF1SessionResult]:
        return self._fetch_rows(
            "/session_result", {"session_key": session_key}, parse_session_result
        )

    def drivers(self, session_key: int) -> list[OpenF1Driver]:
        return self._fetch_rows("/drivers", {"session_key": session_key}, parse_driver)

    def _fetch_rows[Row](
        self, path: str, params: Mapping[str, str | int], parse: Callable[[Mapping[str, Any]], Row]
    ) -> list[Row]:
        payload = self._api.get_json(path, params)
        if payload is None:
            return []
        if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
            raise _unexpected_body(path)
        try:
            return [parse(row) for row in payload]
        except ValueError:
            raise _unexpected_body(path) from None


def create_openf1_client(
    settings: Settings, transport: httpx.BaseTransport | None = None
) -> OpenF1Client:
    limiter = RateLimiter(
        [
            Window(settings.openf1_max_per_second, 1),
            Window(settings.openf1_max_per_minute, 60),
        ]
    )
    api = ApiClient(
        source=SOURCE_NAME,
        base_url=settings.openf1_base_url,
        user_agent=settings.user_agent,
        timeout=settings.http_timeout_seconds,
        max_attempts=settings.http_max_attempts,
        rate_limiter=limiter,
        transport=transport,
    )
    return OpenF1Client(api)
