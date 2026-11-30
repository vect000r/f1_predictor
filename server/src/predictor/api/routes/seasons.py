from fastapi import APIRouter

from predictor.api.deps import AppSettings, DbSession
from predictor.api.schemas.seasons import Seasons
from predictor.season import season_summaries

router = APIRouter()


@router.get("/seasons")
def read_seasons(db: DbSession, settings: AppSettings) -> Seasons:
    return Seasons(seasons=season_summaries(db, settings.min_season))
