from typing import Literal

from predictor.api.schemas.common import ApiModel, ConstructorRef, DriverRef
from predictor.predictions.race import Basis


class RaceBacktestOut(ApiModel):
    races: int
    mean_abs_position_error: float
    spearman_mean: float | None
    winner_hit_rate: float
    podium_overlap: float


class RacePredictionEntry(ApiModel):
    predicted_position: int
    driver: DriverRef
    constructor: ConstructorRef | None
    actual_position: int | None


class RacePrediction(ApiModel):
    season: int | None
    round: int | None
    race_name: str | None
    state: Literal["upcoming", "completed", "unavailable"]
    unavailable_reason: Literal["no_races", "insufficient_data"] | None
    basis: Basis | None
    entries: list[RacePredictionEntry]
    backtest: RaceBacktestOut | None
