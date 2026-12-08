from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from predictor.api.deps import DbSession, Now, RoundPath, season_year
from predictor.api.queries.schedule import race_detail, season_schedule
from predictor.api.schemas.schedule import RaceDetail, Schedule

router = APIRouter()


@router.get("/seasons/{year}/schedule", response_model=Schedule)
def read_schedule(year: Annotated[int, Depends(season_year)], db: DbSession, now: Now) -> Schedule:
    return Schedule(season=year, races=season_schedule(db, year, now))


@router.get("/seasons/{year}/races/{round_number}", response_model=RaceDetail)
def read_race(
    year: Annotated[int, Depends(season_year)], round_number: RoundPath, db: DbSession, now: Now
) -> RaceDetail:
    detail = race_detail(db, year, round_number, now)
    if detail is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return detail
