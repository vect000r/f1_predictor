from typing import Annotated

from fastapi import APIRouter, Depends

from predictor.api.deps import DbSession, Now, season_year
from predictor.api.queries.schedule import season_schedule
from predictor.api.schemas.schedule import Schedule

router = APIRouter()


@router.get("/seasons/{year}/schedule", response_model=Schedule)
def read_schedule(year: Annotated[int, Depends(season_year)], db: DbSession, now: Now) -> Schedule:
    return Schedule(season=year, races=season_schedule(db, year, now))
