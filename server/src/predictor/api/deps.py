import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Path, Query, Request
from sqlalchemy.orm import Session
from starlette.datastructures import State

from predictor.db.models import Season
from predictor.inference.service import PredictionService
from predictor.settings import Settings


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


prediction_service_lock = threading.Lock()


def prediction_service_for(state: State) -> PredictionService:
    with prediction_service_lock:
        if not hasattr(state, "prediction_service"):
            state.prediction_service = PredictionService(
                state.model_store, state.settings.ml_simulations
            )
    return state.prediction_service


def get_prediction_service(request: Request) -> PredictionService:
    return prediction_service_for(request.app.state)


def get_now() -> datetime:
    return datetime.now(UTC)


YEAR_MIN = 1950
YEAR_MAX = 2100
ROUND_MIN = 1
ROUND_MAX = 99

YearPath = Annotated[int, Path(ge=YEAR_MIN, le=YEAR_MAX)]
RoundPath = Annotated[int, Path(ge=ROUND_MIN, le=ROUND_MAX)]
YearQuery = Annotated[int, Query(ge=YEAR_MIN, le=YEAR_MAX)]
RoundQuery = Annotated[int, Query(ge=ROUND_MIN, le=ROUND_MAX)]

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Now = Annotated[datetime, Depends(get_now)]
Predictions = Annotated[PredictionService, Depends(get_prediction_service)]


def season_year(year: YearPath, db: DbSession, settings: AppSettings) -> int:
    if year < settings.min_season or db.get(Season, year) is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return year
