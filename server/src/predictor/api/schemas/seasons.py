from predictor.api.schemas.common import ApiModel


class SeasonSummary(ApiModel):
    year: int
    rounds: int
    completed_rounds: int


class Seasons(ApiModel):
    seasons: list[SeasonSummary]
