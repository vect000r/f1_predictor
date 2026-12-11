import logging

from fastapi import FastAPI

from predictor.api.deps import get_now, prediction_service_for
from predictor.api.routes.predictions import read_championship_history

logger = logging.getLogger(__name__)


def warm_predictions(app: FastAPI) -> None:
    try:
        with app.state.session_factory() as db:
            read_championship_history(
                db, app.state.settings, get_now(), prediction_service_for(app.state), None
            )
    except Exception as error:
        logger.warning("prediction warmup failed: %s", type(error).__name__)
