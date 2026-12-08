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


class ChampionshipBacktestOut(ApiModel):
    checkpoints: int
    mean_abs_points_error: float
    mean_abs_position_error: float
    champion_hit_rate: float


class ChampionshipEntry(ApiModel):
    projected_position: int
    driver: DriverRef
    current_points: float
    projected_points: float
    points_per_race: float


class ChampionshipPrediction(ApiModel):
    season: int | None
    state: Literal["projected", "final", "unavailable"]
    unavailable_reason: Literal["no_completed_rounds", "no_data"] | None
    after_round: int | None
    remaining_races: int
    remaining_sprints: int
    entries: list[ChampionshipEntry]
    backtest: ChampionshipBacktestOut | None
