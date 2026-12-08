from predictor.api.schemas.common import ApiModel, ConstructorRef, DriverRef


class DriverStandingSummary(ApiModel):
    position: int | None
    points: float


class DriverListEntry(ApiModel):
    driver: DriverRef
    nationality: str | None
    permanent_number: int | None
    constructor: ConstructorRef | None
    standing: DriverStandingSummary | None


class DriverList(ApiModel):
    season: int
    drivers: list[DriverListEntry]


class DriverSeasonStanding(ApiModel):
    position: int | None
    points: float
    wins: int


class DriverRound(ApiModel):
    round: int
    race_name: str
    qualifying_position: int | None
    grid: int | None
    position: int | None
    position_text: str | None
    points: float
    sprint_points: float | None


class DriverDetail(ApiModel):
    season: int
    driver: DriverRef
    nationality: str | None
    permanent_number: int | None
    constructors: list[ConstructorRef]
    standing: DriverSeasonStanding | None
    results: list[DriverRound]
