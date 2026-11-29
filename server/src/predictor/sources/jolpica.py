from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from predictor.domain import SessionKind
from predictor.sources.http import SourceResponseError

SOURCE = "jolpica"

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


def parse_sessions(
    data: Mapping[str, Any], race_starts_at: datetime | None
) -> tuple[JolpicaSession, ...]:
    sessions = {
        kind: JolpicaSession(kind, parse_starts_at(data[key]))
        for key, kind in SESSION_KINDS_BY_KEY.items()
        if key in data
    }
    sessions[SessionKind.RACE] = JolpicaSession(SessionKind.RACE, race_starts_at)
    return tuple(sessions.values())


def parse_race(data: Mapping[str, Any]) -> JolpicaRace:
    starts_at = parse_starts_at(data)
    return JolpicaRace(
        season=require_int(data, "season"),
        round=require_int(data, "round"),
        name=require(data, "raceName"),
        circuit=parse_circuit(require(data, "Circuit")),
        starts_at=starts_at,
        sessions=parse_sessions(data, starts_at),
    )
