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
