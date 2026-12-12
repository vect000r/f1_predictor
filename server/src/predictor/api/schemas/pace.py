from predictor.api.schemas.common import ApiModel, ConstructorRef, DriverRef


class StintOut(ApiModel):
    compound: str
    laps: int
    intercept_ms: float
    slope_ms_per_lap: float
    tyre_age_start: int
    tyre_age_end: int


class DriverPace(ApiModel):
    driver: DriverRef
    constructor: ConstructorRef | None
    long_run_pace_gap_ms: float | None
    deg_ms_per_lap: float | None
    best_lap_gap_ms: int | None
    stints: list[StintOut]


class SessionPace(ApiModel):
    type: str
    drivers: list[DriverPace]


class WeatherOut(ApiModel):
    session: str
    rainfall_share: float | None
    track_temp_c: float | None
    air_temp_c: float | None
    wet: bool


class RacePace(ApiModel):
    season: int
    round: int
    sessions: list[SessionPace]
    weather: WeatherOut | None
