from predictor.api.schemas.common import ApiModel, ConstructorRef, DriverRef


class DriverStandingRow(ApiModel):
    position: int | None
    driver: DriverRef
    constructor: ConstructorRef | None
    points: float
    wins: int


class DriverStandings(ApiModel):
    season: int
    round: int | None
    standings: list[DriverStandingRow]


class ConstructorStandingRow(ApiModel):
    position: int | None
    constructor: ConstructorRef
    points: float
    wins: int


class ConstructorStandings(ApiModel):
    season: int
    round: int | None
    standings: list[ConstructorStandingRow]


class HistoryRound(ApiModel):
    round: int
    race_name: str | None


class DriverHistory(ApiModel):
    driver: DriverRef
    points: list[float | None]


class StandingsHistory(ApiModel):
    season: int
    rounds: list[HistoryRound]
    drivers: list[DriverHistory]
