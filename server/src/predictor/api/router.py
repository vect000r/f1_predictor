from fastapi import APIRouter

from predictor.api.routes import (
    drivers,
    pace,
    predictions,
    schedule,
    seasons,
    standings,
    status,
)

api_router = APIRouter()
for route_module in (status, seasons, schedule, standings, drivers, predictions, pace):
    api_router.include_router(route_module.router)
