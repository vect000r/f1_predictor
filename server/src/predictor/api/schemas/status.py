from datetime import datetime
from typing import Literal

from predictor.api.schemas.common import ApiModel
from predictor.domain import SessionKind
from predictor.season import Phase


class NextEvent(ApiModel):
    season: int
    round: int
    race_name: str
    session: SessionKind
    starts_at: datetime


class ModelInfo(ApiModel):
    tag: str
    created_at: datetime
    data_cutoff_season: int
    data_cutoff_round: int
    objective: str


class Status(ApiModel):
    phase: Phase
    season: int | None
    standings_season: int | None
    latest_completed_round: int | None
    next_event: NextEvent | None
    last_sync_at: datetime | None
    last_sync_status: Literal["ok", "failed"] | None
    model: ModelInfo | None
