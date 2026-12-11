from datetime import datetime
from typing import Literal

from pydantic import Field

from predictor.api.schemas.common import ApiModel, ConstructorRef, DriverRef
from predictor.predictions.race import Basis

ModelBasis = Literal["model_pre_qualifying", "model_post_qualifying"]
RaceState = Literal["upcoming", "completed", "unavailable"]
ModelUnavailable = Literal["no_model", "no_races", "insufficient_data"]


class ModelOut(ApiModel):
    tag: str
    created_at: datetime
    data_cutoff_season: int
    data_cutoff_round: int
    objective: str


class CalibrationOut(ApiModel):
    brier_win: float
    brier_podium: float
    log_loss_win: float
    races: int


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
    p_win: float | None = None
    p_podium: float | None = None
    p_points: float | None = None
    p_dnf: float | None = None
    expected_position: float | None = None
    low_data: bool | None = None


class RacePrediction(ApiModel):
    season: int | None
    round: int | None
    race_name: str | None
    state: RaceState
    unavailable_reason: Literal["no_races", "insufficient_data"] | None
    basis: Basis | ModelBasis | None
    entries: list[RacePredictionEntry]
    backtest: RaceBacktestOut | None
    model: ModelOut | None = None
    calibration: CalibrationOut | None = None
    in_sample: bool = False


class QualifyingEntry(ApiModel):
    predicted_position: int
    driver: DriverRef
    constructor: ConstructorRef
    p_pole: float
    p_top10: float
    expected_position: float
    low_data: bool
    actual_position: int | None


class QualifyingPrediction(ApiModel):
    season: int | None
    round: int | None
    race_name: str | None
    state: RaceState
    unavailable_reason: ModelUnavailable | None
    model: ModelOut | None
    entries: list[QualifyingEntry]


class HeadToHead(ApiModel):
    a: int
    b: int


class TeammateBattle(ApiModel):
    constructor: ConstructorRef
    drivers: tuple[DriverRef, DriverRef]
    p_a_ahead: float
    quali_p_a_ahead: float
    season_h2h: HeadToHead


class TeammatesPrediction(ApiModel):
    season: int | None
    round: int | None
    race_name: str | None
    state: RaceState
    unavailable_reason: ModelUnavailable | None
    model: ModelOut | None
    teams: list[TeammateBattle]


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
    p_title: float | None = None
    p_top3: float | None = None
    expected_points: float | None = None
    points_p10: float | None = None
    points_p90: float | None = None


class ConstructorOutlook(ApiModel):
    constructor: ConstructorRef
    current_points: float
    expected_points: float
    p_title: float
    points_p10: float
    points_p90: float


class ChampionshipPrediction(ApiModel):
    season: int | None
    state: Literal["projected", "final", "unavailable"]
    unavailable_reason: Literal["no_completed_rounds", "no_data"] | None
    after_round: int | None
    remaining_races: int
    remaining_sprints: int
    entries: list[ChampionshipEntry]
    backtest: ChampionshipBacktestOut | None
    basis: Literal["model", "v1"] = "v1"
    constructors: list[ConstructorOutlook] = Field(default_factory=list)


class DriverTitleOdds(ApiModel):
    driver_id: str
    p_title: float


class ConstructorTitleOdds(ApiModel):
    constructor_id: str
    p_title: float


class TitleOddsRound(ApiModel):
    after_round: int
    drivers: list[DriverTitleOdds]
    constructors: list[ConstructorTitleOdds]


class ChampionshipHistory(ApiModel):
    season: int | None
    state: Literal["available", "unavailable"]
    unavailable_reason: Literal["no_model", "no_completed_rounds", "no_data"] | None
    rounds: list[TitleOddsRound]
