from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from predictor.api.deps import AppSettings, DbSession, RoundQuery, YearQuery
from predictor.api.queries.predictions import constructors_by_driver, drivers_by_id, find_race
from predictor.api.schemas.common import ConstructorRef, DriverRef
from predictor.api.schemas.predictions import (
    RaceBacktestOut,
    RacePrediction,
    RacePredictionEntry,
)
from predictor.db.models import Race
from predictor.predictions import race as race_model
from predictor.predictions.loaders import load_prior_positions_by_race, load_race_history
from predictor.season import active_race_counts, latest_completed_race, next_race

router = APIRouter(prefix="/predictions")

OptionalSeason = Annotated[YearQuery | None, Query()]
OptionalRound = Annotated[RoundQuery | None, Query(alias="round")]

UNPROCESSABLE = 422
NOT_FOUND = 404


def unavailable(race: Race, reason: str) -> RacePrediction:
    return RacePrediction(
        season=race.season,
        round=race.round,
        race_name=race.name,
        state="unavailable",
        unavailable_reason=reason,
        basis=None,
        entries=[],
        backtest=None,
    )


def predict_target(db: DbSession, settings: AppSettings, race: Race) -> RacePrediction:
    history = load_race_history(db, settings.min_season)
    target = next(record for record in history if record.key == (race.season, race.round))
    prior_by_race = load_prior_positions_by_race(db, history)
    prediction = race_model.predict_race(
        target, history, prior_by_race.get(target.key, {}), settings.race_form_window
    )
    if prediction is None:
        return unavailable(race, "insufficient_data")
    backtest = race_model.backtest(
        history, prediction.basis, settings.race_form_window, prior_by_race
    )
    drivers = drivers_by_id(db, prediction.order)
    teams = constructors_by_driver(db, prediction.order, race)
    entries = [
        RacePredictionEntry(
            predicted_position=position,
            driver=DriverRef.model_validate(drivers[driver_id]),
            constructor=ConstructorRef.model_validate(teams[driver_id])
            if driver_id in teams
            else None,
            actual_position=target.finishing.get(driver_id),
        )
        for position, driver_id in enumerate(prediction.order, start=1)
    ]
    return RacePrediction(
        season=race.season,
        round=race.round,
        race_name=race.name,
        state="completed" if target.completed else "upcoming",
        unavailable_reason=None,
        basis=prediction.basis,
        entries=entries,
        backtest=RaceBacktestOut.model_validate(backtest) if backtest else None,
    )


def no_races() -> RacePrediction:
    return RacePrediction(
        season=None,
        round=None,
        race_name=None,
        state="unavailable",
        unavailable_reason="no_races",
        basis=None,
        entries=[],
        backtest=None,
    )


def default_target(db: DbSession, settings: AppSettings, season: int | None) -> Race | None:
    if season is None:
        season = max(active_race_counts(db, settings.min_season), default=None)
        if season is None:
            return None
        return next_race(db, season) or latest_completed_race(db, settings.min_season)
    return next_race(db, season) or latest_completed_race(db, settings.min_season, season)


@router.get("/race", response_model=RacePrediction)
def read_race_prediction(
    db: DbSession,
    settings: AppSettings,
    season: OptionalSeason = None,
    round_number: OptionalRound = None,
) -> RacePrediction:
    if season is None and round_number is not None:
        raise HTTPException(status_code=UNPROCESSABLE, detail="round needs a season")
    if round_number is None:
        race = default_target(db, settings, season)
        if race is None and season is None:
            return no_races()
    else:
        race = find_race(db, season, round_number) if season >= settings.min_season else None
    if race is None:
        raise HTTPException(status_code=NOT_FOUND, detail="Not Found")
    return predict_target(db, settings, race)
