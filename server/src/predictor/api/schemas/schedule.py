from datetime import date as calendar_date

from predictor.api.schemas.common import (
    ApiModel,
    CircuitRef,
    ConstructorRef,
    DriverRef,
    SessionRef,
)
from predictor.season import RaceStatus


class RaceSummary(ApiModel):
    round: int
    name: str
    date: calendar_date
    circuit: CircuitRef
    has_sprint: bool
    status: RaceStatus
    sessions: list[SessionRef]


class Schedule(ApiModel):
    season: int
    races: list[RaceSummary]


class QualifyingRow(ApiModel):
    position: int | None
    driver: DriverRef
    constructor: ConstructorRef
    car_number: int | None
    q1: str | None
    q2: str | None
    q3: str | None


class RaceResults(ApiModel):
    qualifying: list[QualifyingRow]
    sprint: list[None]
    race: list[None]


class RaceDetail(RaceSummary):
    season: int
    results: RaceResults
