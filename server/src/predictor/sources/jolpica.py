from collections.abc import Callable, Mapping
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


@dataclass(frozen=True)
class JolpicaConstructor:
    id: str
    name: str
    nationality: str | None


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
    )


def parse_constructor(data: Mapping[str, Any]) -> JolpicaConstructor:
    return JolpicaConstructor(
        id=require(data, "constructorId"),
        name=require(data, "name"),
        nationality=data.get("nationality"),
    )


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


class JolpicaClient:
    def __init__(self, api: ApiClient, page_size: int = PAGE_SIZE) -> None:
        self._api = api
        self._page_size = page_size

    def current_schedule(self) -> list[JolpicaRace]:
        return self._schedule("current")

    def schedule(self, season: int) -> list[JolpicaRace]:
        return self._schedule(str(season))

    def fetch_all(self, path: str, table_key: str, list_key: str) -> list[Mapping[str, Any]]:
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
            rows.extend(require(require(metadata, table_key), list_key))
            offset = reported_offset + reported_limit
            if offset >= total:
                return rows
            if reported_limit == 0:
                raise SourceResponseError(SOURCE, f"{SOURCE} returned a limit of 0 for {path}")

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
            raise SourceResponseError(
                SOURCE, f"{SOURCE} returned an unexpected body for {path}"
            ) from None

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
