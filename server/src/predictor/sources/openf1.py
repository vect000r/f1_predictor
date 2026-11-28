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


def session_kind(session_name: str | None) -> SessionKind | None:
    return SESSION_KINDS.get(session_name) if session_name else None


def parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_meeting(row: Mapping[str, Any]) -> OpenF1Meeting:
    return OpenF1Meeting(
        meeting_key=row["meeting_key"],
        name=row["meeting_name"],
        country_name=row.get("country_name"),
        date_start=parse_datetime(row["date_start"]),
        is_cancelled=bool(row.get("is_cancelled")),
    )


def parse_session(row: Mapping[str, Any]) -> OpenF1Session:
    return OpenF1Session(
        session_key=row["session_key"],
        meeting_key=row["meeting_key"],
        kind=session_kind(row.get("session_name")),
        date_start=parse_datetime(row["date_start"]),
        date_end=parse_datetime(row["date_end"]),
        year=row["year"],
        country_name=row.get("country_name"),
        circuit_short_name=row.get("circuit_short_name"),
        is_cancelled=bool(row.get("is_cancelled")),
    )


class OpenF1Client:
    def __init__(self, api: ApiClient) -> None:
        self._api = api

    def meetings(self, year: int) -> list[OpenF1Meeting]:
        return self._fetch_rows("/meetings", {"year": year}, parse_meeting)

    def sessions(self, year: int) -> list[OpenF1Session]:
        return self._fetch_rows("/sessions", {"year": year}, parse_session)

    def _fetch_rows[Row](
        self, path: str, params: Mapping[str, str | int], parse: Callable[[Mapping[str, Any]], Row]
    ) -> list[Row]:
        payload = self._api.get_json(path, params)
        if payload is None:
            return []
        try:
            return [parse(row) for row in payload]
        except (KeyError, TypeError, ValueError):
            raise SourceResponseError(
                SOURCE_NAME, f"{SOURCE_NAME} returned an unexpected body for {path}"
            ) from None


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
