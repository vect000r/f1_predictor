from collections.abc import Mapping
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import ValidationError

from predictor.api.deps import (
    AppSettings,
    DbSession,
    Now,
    Predictions,
    RoundQuery,
    YearQuery,
)
from predictor.api.queries.predictions import (
    constructor_points_after,
    constructor_refs,
    constructors_by_driver,
    driver_refs,
    drivers_by_id,
    find_race,
    races_after,
    session_positions,
)
from predictor.api.schemas.common import ConstructorRef, DriverRef
from predictor.api.schemas.predictions import (
    CalibrationOut,
    ChampionshipBacktestOut,
    ChampionshipEntry,
    ChampionshipHistory,
    ChampionshipPrediction,
    ConstructorOutlook,
    ConstructorTitleOdds,
    DriverTitleOdds,
    HeadToHead,
    ModelOut,
    QualifyingEntry,
    QualifyingPrediction,
    RaceBacktestOut,
    RacePrediction,
    RacePredictionEntry,
    TeammateBattle,
    TeammatesPrediction,
    TitleOddsRound,
)
from predictor.db.models import Race, Season
from predictor.domain import SessionKind
from predictor.inference.service import Context, PredictionService, Replay
from predictor.model.app_history import race_info
from predictor.model.championship_sim import ChampionshipForecast
from predictor.model.features import RACE_POST
from predictor.predictions import championship as championship_model
from predictor.predictions import race as race_model
from predictor.predictions.loaders import (
    load_prior_positions_by_race,
    load_race_history,
    load_seasons,
)
from predictor.season import (
    active_race_counts,
    latest_completed_race,
    next_race,
    resolve_status,
)

router = APIRouter(prefix="/predictions")

OptionalSeason = Annotated[YearQuery | None, Query()]
OptionalRound = Annotated[RoundQuery | None, Query(alias="round")]

UNPROCESSABLE = 422
NOT_FOUND = 404
PROBABILITY_DECIMALS = 3
POSITION_DECIMALS = 2
POINTS_DECIMALS = 1
NEGLIGIBLE_TITLE_CHANCE = 0.001


def probability(value: float) -> float:
    return round(value, PROBABILITY_DECIMALS)


def model_out(context: Context) -> ModelOut:
    manifest = context.model.manifest
    return ModelOut(
        tag=context.model.tag,
        created_at=manifest.created_at,
        data_cutoff_season=manifest.data_cutoff.season,
        data_cutoff_round=manifest.data_cutoff.round,
        objective=manifest.objective,
    )


def model_backtest(context: Context, mode: str) -> RaceBacktestOut | None:
    manifest = context.model.manifest
    try:
        scores = manifest.metrics["backtest"]["models"][mode][manifest.objective]
        return RaceBacktestOut.model_validate(scores)
    except (KeyError, TypeError, ValidationError):
        return None


def model_calibration(context: Context, mode: str) -> CalibrationOut | None:
    manifest = context.model.manifest
    try:
        backtest = manifest.metrics["backtest"]
        chances = backtest["probabilities"][mode]
        return CalibrationOut(
            brier_win=chances["win"]["model"]["brier"],
            brier_podium=chances["podium"]["model"]["brier"],
            log_loss_win=chances["win"]["model"]["log_loss"],
            races=backtest["models"][mode][manifest.objective]["races"],
        )
    except (KeyError, TypeError, ValidationError):
        return None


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


def model_race_prediction(
    db: DbSession, context: Context, service: PredictionService, race: Race
) -> RacePrediction | None:
    forecast = service.race(context, race_info(race))
    if forecast is None:
        return None
    driver_ids = [driver.driver_id for driver in forecast.drivers]
    drivers = driver_refs(db, driver_ids, context.names)
    teams = constructor_refs(
        db, {driver.constructor_id for driver in forecast.drivers}, context.names
    )
    actual = session_positions(db, race, SessionKind.RACE)
    basis = "model_post_qualifying" if forecast.mode == RACE_POST else "model_pre_qualifying"
    return RacePrediction(
        season=race.season,
        round=race.round,
        race_name=race.name,
        state="completed" if actual else "upcoming",
        unavailable_reason=None,
        basis=basis,
        entries=[
            RacePredictionEntry(
                predicted_position=position,
                driver=drivers[driver.driver_id],
                constructor=teams[driver.constructor_id],
                actual_position=actual.get(driver.driver_id),
                p_win=probability(driver.p_win),
                p_podium=probability(driver.p_podium),
                p_points=probability(driver.p_points),
                p_dnf=probability(driver.p_dnf),
                expected_position=round(driver.expected_position, POSITION_DECIMALS),
                low_data=driver.low_data,
            )
            for position, driver in enumerate(forecast.drivers, start=1)
        ],
        backtest=model_backtest(context, forecast.mode),
        model=model_out(context),
        calibration=model_calibration(context, forecast.mode),
        in_sample=bool(actual) and (race.season, race.round) <= context.cutoff,
    )


def requested_race(
    db: DbSession, settings: AppSettings, season: int | None, round_number: int | None
) -> Race | None:
    if season is None and round_number is not None:
        raise HTTPException(status_code=UNPROCESSABLE, detail="round needs a season")
    if round_number is None:
        race = default_target(db, settings, season)
        if race is None and season is None:
            return None
    else:
        race = find_race(db, season, round_number) if season >= settings.min_season else None
    if race is None:
        raise HTTPException(status_code=NOT_FOUND, detail="Not Found")
    return race


@router.get("/race", response_model=RacePrediction)
def read_race_prediction(
    db: DbSession,
    settings: AppSettings,
    service: Predictions,
    season: OptionalSeason = None,
    round_number: OptionalRound = None,
) -> RacePrediction:
    race = requested_race(db, settings, season, round_number)
    if race is None:
        return no_races()
    context = service.context(db)
    if context is None:
        return predict_target(db, settings, race)
    return service.cache.get_or_compute(
        context.cache_key("race", race.season, race.round),
        lambda: (
            model_race_prediction(db, context, service, race) or predict_target(db, settings, race)
        ),
    )


def empty_qualifying(race: Race | None, reason: str) -> QualifyingPrediction:
    return QualifyingPrediction(
        season=race.season if race else None,
        round=race.round if race else None,
        race_name=race.name if race else None,
        state="unavailable",
        unavailable_reason=reason,
        model=None,
        entries=[],
    )


def model_qualifying(
    db: DbSession, context: Context, service: PredictionService, race: Race
) -> QualifyingPrediction:
    forecast = service.qualifying(context, race_info(race))
    if forecast is None:
        return empty_qualifying(race, "insufficient_data")
    drivers = driver_refs(db, [d.driver_id for d in forecast.drivers], context.names)
    teams = constructor_refs(db, {d.constructor_id for d in forecast.drivers}, context.names)
    actual = session_positions(db, race, SessionKind.QUALIFYING)
    return QualifyingPrediction(
        season=race.season,
        round=race.round,
        race_name=race.name,
        state="completed" if actual else "upcoming",
        unavailable_reason=None,
        model=model_out(context),
        entries=[
            QualifyingEntry(
                predicted_position=position,
                driver=drivers[driver.driver_id],
                constructor=teams[driver.constructor_id],
                p_pole=probability(driver.p_win),
                p_top10=probability(driver.p_points),
                expected_position=round(driver.expected_position, POSITION_DECIMALS),
                low_data=driver.low_data,
                actual_position=actual.get(driver.driver_id),
            )
            for position, driver in enumerate(forecast.drivers, start=1)
        ],
    )


@router.get("/qualifying", response_model=QualifyingPrediction)
def read_qualifying_prediction(
    db: DbSession,
    settings: AppSettings,
    service: Predictions,
    season: OptionalSeason = None,
    round_number: OptionalRound = None,
) -> QualifyingPrediction:
    race = requested_race(db, settings, season, round_number)
    if race is None:
        return empty_qualifying(None, "no_races")
    context = service.context(db)
    if context is None:
        return empty_qualifying(race, "no_model")
    return service.cache.get_or_compute(
        context.cache_key("qualifying", race.season, race.round),
        lambda: model_qualifying(db, context, service, race),
    )


def empty_teammates(race: Race | None, reason: str) -> TeammatesPrediction:
    return TeammatesPrediction(
        season=race.season if race else None,
        round=race.round if race else None,
        race_name=race.name if race else None,
        state="unavailable",
        unavailable_reason=reason,
        model=None,
        teams=[],
    )


def model_teammates(
    db: DbSession, context: Context, service: PredictionService, race: Race
) -> TeammatesPrediction:
    duels = service.teammates(context, race_info(race))
    if duels is None:
        return empty_teammates(race, "insufficient_data")
    drivers = driver_refs(db, [d for duel in duels for d in duel.drivers], context.names)
    teams = constructor_refs(db, {duel.constructor_id for duel in duels}, context.names)
    completed = bool(session_positions(db, race, SessionKind.RACE))
    return TeammatesPrediction(
        season=race.season,
        round=race.round,
        race_name=race.name,
        state="completed" if completed else "upcoming",
        unavailable_reason=None,
        model=model_out(context),
        teams=[
            TeammateBattle(
                constructor=teams[duel.constructor_id],
                drivers=(drivers[duel.drivers[0]], drivers[duel.drivers[1]]),
                p_a_ahead=probability(duel.p_a_ahead),
                quali_p_a_ahead=probability(duel.quali_p_a_ahead),
                season_h2h=HeadToHead(a=duel.wins[0], b=duel.wins[1]),
            )
            for duel in duels
        ],
    )


@router.get("/teammates", response_model=TeammatesPrediction)
def read_teammate_prediction(
    db: DbSession,
    settings: AppSettings,
    service: Predictions,
    season: OptionalSeason = None,
    round_number: OptionalRound = None,
) -> TeammatesPrediction:
    race = requested_race(db, settings, season, round_number)
    if race is None:
        return empty_teammates(None, "no_races")
    context = service.context(db)
    if context is None:
        return empty_teammates(race, "no_model")
    return service.cache.get_or_compute(
        context.cache_key("teammates", race.season, race.round),
        lambda: model_teammates(db, context, service, race),
    )


def unavailable_championship(season: int | None, reason: str) -> ChampionshipPrediction:
    return ChampionshipPrediction(
        season=season,
        state="unavailable",
        unavailable_reason=reason,
        after_round=None,
        remaining_races=0,
        remaining_sprints=0,
        entries=[],
        backtest=None,
    )


def contiguous_round(data: championship_model.SeasonData) -> int:
    after_round = 0
    for info in sorted(data.rounds, key=lambda item: item.round):
        if info.cancelled:
            continue
        if not info.completed:
            break
        after_round = info.round
    return after_round


def championship_season(
    db: DbSession, settings: AppSettings, now: Now, season: int | None
) -> int | None:
    if season is None:
        return resolve_status(db, now, settings.min_season).standings_season
    if season < settings.min_season or db.get(Season, season) is None:
        raise HTTPException(status_code=NOT_FOUND, detail="Not Found")
    return season


def projected_championship(
    db: DbSession, settings: AppSettings, season: int
) -> ChampionshipPrediction:
    all_seasons = load_seasons(db, settings.min_season)
    data = all_seasons.get(season)
    after_round = contiguous_round(data) if data else 0
    if data is None or after_round == 0:
        return unavailable_championship(season, "no_completed_rounds")
    projection = championship_model.project(data, after_round)
    drivers = drivers_by_id(db, [entry.driver_id for entry in projection.entries])
    backtest = championship_model.backtest(list(all_seasons.values()))
    return ChampionshipPrediction(
        season=season,
        state="final" if championship_model.is_complete(data) else "projected",
        unavailable_reason=None,
        after_round=projection.after_round,
        remaining_races=projection.remaining_races,
        remaining_sprints=projection.remaining_sprints,
        entries=[
            ChampionshipEntry(
                projected_position=entry.projected_position,
                driver=DriverRef.model_validate(drivers[entry.driver_id]),
                current_points=entry.current_points,
                projected_points=entry.projected_points,
                points_per_race=entry.points_per_race,
            )
            for entry in projection.entries
        ],
        backtest=ChampionshipBacktestOut.model_validate(backtest) if backtest else None,
    )


def constructor_totals(
    db: DbSession, context: Context, season: int, after_round: int
) -> Mapping[str, float]:
    if stored := constructor_points_after(db, season, after_round):
        return stored
    totals: dict[str, float] = {}
    for entry in context.history.entries:
        if entry.season == season and entry.round <= after_round and entry.points is not None:
            totals[entry.constructor_id] = totals.get(entry.constructor_id, 0.0) + entry.points
    return totals


def season_outlook(
    db: DbSession,
    context: Context,
    service: PredictionService,
    data: championship_model.SeasonData,
    after_round: int,
    replay: Replay | None = None,
) -> tuple[ChampionshipForecast, Mapping[str, float]]:
    constructor_points = constructor_totals(db, context, data.season, after_round)
    forecast = service.championship(
        context,
        data.season,
        after_round,
        championship_model.current_points(data, after_round),
        constructor_points,
        [race_info(race) for race in races_after(db, data.season, after_round)],
        replay,
    )
    return forecast, constructor_points


def with_model_outlook(
    db: DbSession,
    settings: AppSettings,
    context: Context,
    service: PredictionService,
    base: ChampionshipPrediction,
) -> ChampionshipPrediction:
    data = load_seasons(db, settings.min_season)[base.season]
    forecast, current = season_outlook(db, context, service, data, base.after_round)
    if not forecast.drivers:
        return base
    entries = []
    for entry in base.entries:
        outlook = forecast.drivers.get(entry.driver.id)
        if outlook is None:
            entries.append(entry)
            continue
        entries.append(
            entry.model_copy(
                update={
                    "p_title": probability(outlook.p_title),
                    "p_top3": probability(outlook.p_top3),
                    "expected_points": round(outlook.expected_points, POINTS_DECIMALS),
                    "points_p10": round(outlook.points_p10, POINTS_DECIMALS),
                    "points_p90": round(outlook.points_p90, POINTS_DECIMALS),
                }
            )
        )
    teams = constructor_refs(db, forecast.constructors.keys(), context.names)
    ranked = sorted(
        forecast.constructors.items(),
        key=lambda item: (-item[1].expected_points, -item[1].p_title, item[0]),
    )
    constructors = [
        ConstructorOutlook(
            constructor=teams[constructor_id],
            current_points=round(current.get(constructor_id, 0.0), POINTS_DECIMALS),
            expected_points=round(outlook.expected_points, POINTS_DECIMALS),
            p_title=probability(outlook.p_title),
            points_p10=round(outlook.points_p10, POINTS_DECIMALS),
            points_p90=round(outlook.points_p90, POINTS_DECIMALS),
        )
        for constructor_id, outlook in ranked
    ]
    return base.model_copy(
        update={"basis": "model", "entries": entries, "constructors": constructors}
    )


@router.get("/championship", response_model=ChampionshipPrediction)
def read_championship_prediction(
    db: DbSession,
    settings: AppSettings,
    now: Now,
    service: Predictions,
    season: OptionalSeason = None,
) -> ChampionshipPrediction:
    season = championship_season(db, settings, now, season)
    if season is None:
        return unavailable_championship(None, "no_data")
    context = service.context(db)
    if context is None:
        return projected_championship(db, settings, season)

    def compute() -> ChampionshipPrediction:
        base = projected_championship(db, settings, season)
        if base.state == "unavailable":
            return base
        return with_model_outlook(db, settings, context, service, base)

    return service.cache.get_or_compute(context.cache_key("championship", season), compute)


def unavailable_history(season: int | None, reason: str) -> ChampionshipHistory:
    return ChampionshipHistory(
        season=season, state="unavailable", unavailable_reason=reason, rounds=[]
    )


def title_odds_history(
    db: DbSession,
    settings: AppSettings,
    context: Context,
    service: PredictionService,
    season: int,
) -> ChampionshipHistory:
    data = load_seasons(db, settings.min_season).get(season)
    last_round = contiguous_round(data) if data else 0
    if data is None or last_round == 0:
        return unavailable_history(season, "no_completed_rounds")
    replay = Replay(context)
    forecasts = [
        (info.round, season_outlook(db, context, service, data, info.round, replay)[0])
        for info in sorted(data.rounds, key=lambda item: item.round)
        if info.completed and not info.cancelled and info.round <= last_round
    ]
    contenders = {
        driver_id
        for _, forecast in forecasts
        for driver_id, outlook in forecast.drivers.items()
        if outlook.p_title >= NEGLIGIBLE_TITLE_CHANCE
    }
    return ChampionshipHistory(
        season=season,
        state="available",
        unavailable_reason=None,
        rounds=[
            TitleOddsRound(
                after_round=after_round,
                drivers=[
                    DriverTitleOdds(driver_id=driver_id, p_title=probability(outlook.p_title))
                    for driver_id, outlook in sorted(forecast.drivers.items())
                    if driver_id in contenders
                ],
                constructors=[
                    ConstructorTitleOdds(
                        constructor_id=constructor_id, p_title=probability(outlook.p_title)
                    )
                    for constructor_id, outlook in sorted(forecast.constructors.items())
                ],
            )
            for after_round, forecast in forecasts
        ],
    )


@router.get("/championship/history", response_model=ChampionshipHistory)
def read_championship_history(
    db: DbSession,
    settings: AppSettings,
    now: Now,
    service: Predictions,
    season: OptionalSeason = None,
) -> ChampionshipHistory:
    season = championship_season(db, settings, now, season)
    if season is None:
        return unavailable_history(None, "no_data")
    context = service.context(db)
    if context is None:
        return unavailable_history(season, "no_model")
    return service.cache.get_or_compute(
        context.cache_key("championship_history", season),
        lambda: title_odds_history(db, settings, context, service, season),
    )
