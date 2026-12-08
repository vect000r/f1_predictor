from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path

from predictor.api.deps import DbSession, season_year
from predictor.api.queries.drivers import driver_detail, season_driver_entries
from predictor.api.schemas.drivers import DriverDetail, DriverList

router = APIRouter()

DriverId = Annotated[str, Path(pattern=r"^[a-z0-9_]{1,64}$")]


@router.get("/seasons/{year}/drivers", response_model=DriverList)
def read_season_drivers(year: Annotated[int, Depends(season_year)], db: DbSession) -> DriverList:
    return DriverList(season=year, drivers=season_driver_entries(db, year))


@router.get("/seasons/{year}/drivers/{driver_id}", response_model=DriverDetail)
def read_driver_detail(
    year: Annotated[int, Depends(season_year)], driver_id: DriverId, db: DbSession
) -> DriverDetail:
    detail = driver_detail(db, year, driver_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return detail
