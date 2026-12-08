from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from predictor.api.deps import DbSession, RoundQuery, season_year
from predictor.api.queries.standings import (
    constructor_standing_rows,
    driver_history,
    driver_standing_rows,
    history_rounds,
    latest_constructor_standings_round,
    latest_driver_standings_round,
)
from predictor.api.schemas.standings import ConstructorStandings, DriverStandings, StandingsHistory

router = APIRouter()

OptionalRound = Annotated[RoundQuery | None, Query(alias="round")]


@router.get("/seasons/{year}/standings/drivers", response_model=DriverStandings)
def read_driver_standings(
    year: Annotated[int, Depends(season_year)],
    db: DbSession,
    round_number: OptionalRound = None,
) -> DriverStandings:
    if round_number is None:
        round_number = latest_driver_standings_round(db, year)
        if round_number is None:
            return DriverStandings(season=year, round=None, standings=[])
    rows = driver_standing_rows(db, year, round_number)
    if not rows:
        raise HTTPException(status_code=404, detail="Not Found")
    return DriverStandings(season=year, round=round_number, standings=rows)


@router.get("/seasons/{year}/standings/constructors", response_model=ConstructorStandings)
def read_constructor_standings(
    year: Annotated[int, Depends(season_year)],
    db: DbSession,
    round_number: OptionalRound = None,
) -> ConstructorStandings:
    if round_number is None:
        round_number = latest_constructor_standings_round(db, year)
        if round_number is None:
            return ConstructorStandings(season=year, round=None, standings=[])
    rows = constructor_standing_rows(db, year, round_number)
    if not rows:
        raise HTTPException(status_code=404, detail="Not Found")
    return ConstructorStandings(season=year, round=round_number, standings=rows)


@router.get("/seasons/{year}/standings/drivers/history", response_model=StandingsHistory)
def read_driver_standings_history(
    year: Annotated[int, Depends(season_year)], db: DbSession
) -> StandingsHistory:
    rounds = history_rounds(db, year)
    return StandingsHistory(season=year, rounds=rounds, drivers=driver_history(db, year, rounds))
