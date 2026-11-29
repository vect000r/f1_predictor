from typing import Annotated

from fastapi import APIRouter, Depends

from predictor.api.deps import DbSession, season_year
from predictor.api.queries.drivers import season_driver_entries
from predictor.api.schemas.drivers import DriverList

router = APIRouter()


@router.get("/seasons/{year}/drivers", response_model=DriverList)
def read_season_drivers(year: Annotated[int, Depends(season_year)], db: DbSession) -> DriverList:
    return DriverList(season=year, drivers=season_driver_entries(db, year))
