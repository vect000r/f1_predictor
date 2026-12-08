from datetime import date as calendar_date

from predictor.api.schemas.common import (
    ApiModel,
    CircuitRef,
    ConstructorRef,
    DriverRef,
    SessionRef,
)
from predictor.domain import DataSource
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


class ResultRow(ApiModel):
    position: int | None
    position_text: str
    driver: DriverRef
    constructor: ConstructorRef
    car_number: int | None
    grid: int | None
    points: float
    status: str | None
    laps: int | None
    source: DataSource


class RaceResults(ApiModel):
    qualifying: list[QualifyingRow]
    sprint: list[ResultRow]
    race: list[ResultRow]


class RaceDetail(RaceSummary):
    season: int
    results: RaceResults
