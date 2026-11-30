from datetime import date as calendar_date

from predictor.api.schemas.common import ApiModel, CircuitRef, SessionRef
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
