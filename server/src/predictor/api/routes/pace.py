from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from predictor.api.deps import DbSession, Predictions, RoundPath, YearPath
from predictor.api.queries.predictions import (
    constructor_refs,
    constructors_by_driver,
    driver_refs,
    find_race,
)
from predictor.api.schemas.pace import DriverPace, RacePace, SessionPace, StintOut, WeatherOut
from predictor.db.models import PracticeAggregate, Race, SessionWeatherSummary
from predictor.inference.service import Context
from predictor.model.app_history import app_aggregate, app_weather
from predictor.model.features import clip_long_runs
from predictor.model.history_db import Names, read_race_telemetry
from predictor.model.records import RaceKey, SessionAggregate, SessionWeather, Telemetry
from predictor.model.telemetry import SESSION_ORDER

router = APIRouter()

NOT_FOUND = 404
DECIMALS = 1
NO_NAMES = Names({}, {})


@dataclass(frozen=True)
class RaceData:
    telemetry: Telemetry = field(default_factory=Telemetry)
    stints: Mapping[tuple[str, str], Sequence[Mapping[str, Any]]] = field(default_factory=dict)


def app_data(db: Session, race: Race) -> RaceData:
    rows = db.scalars(select(PracticeAggregate).where(PracticeAggregate.race_id == race.id)).all()
    weather = db.scalars(
        select(SessionWeatherSummary).where(SessionWeatherSummary.race_id == race.id)
    )
    return RaceData(
        Telemetry(
            tuple(app_aggregate(race.season, race.round, row) for row in rows),
            tuple(app_weather(race.season, race.round, row) for row in weather),
        ),
        {(row.session_type, row.driver_id): row.stints for row in rows},
    )


def bundle_data(context: Context, key: RaceKey) -> RaceData:
    engine = create_engine(context.model.history_url)
    try:
        return RaceData(*read_race_telemetry(engine, key))
    finally:
        engine.dispose()


def race_data(db: Session, race: Race | None, context: Context | None, key: RaceKey) -> RaceData:
    stored = app_data(db, race) if race else RaceData()
    if stored.telemetry.sessions or stored.telemetry.weather or context is None:
        return stored
    return bundle_data(context, key)


def constructor_ids(
    db: Session, race: Race | None, context: Context | None, key: RaceKey, drivers: set[str]
) -> dict[str, str]:
    entries = context.history.entries_for(key) if context else ()
    found = {entry.driver_id: entry.constructor_id for entry in entries}
    if race:
        stored = constructors_by_driver(db, drivers, race)
        found |= {driver_id: team.id for driver_id, team in stored.items()}
    return found


def rounded(value: float | None) -> float | None:
    return None if value is None else round(value, DECIMALS)


def session_drivers(
    rows: Sequence[SessionAggregate],
    data: RaceData,
    drivers: Mapping[str, Any],
    teams: Mapping[str, str],
    constructors: Mapping[str, Any],
) -> list[DriverPace]:
    clipped = clip_long_runs(rows)
    fastest_run = min(
        (row.long_run_pace_ms for row in clipped if row.long_run_pace_ms is not None),
        default=None,
    )
    fastest_lap = min((row.best_lap_ms for row in clipped if row.best_lap_ms), default=None)
    found = [
        DriverPace(
            driver=drivers[row.driver_id],
            constructor=constructors.get(teams.get(row.driver_id)),
            long_run_pace_gap_ms=(
                None
                if row.long_run_pace_ms is None
                else rounded(row.long_run_pace_ms - fastest_run)
            ),
            deg_ms_per_lap=rounded(row.long_run_deg_ms),
            best_lap_gap_ms=row.best_lap_ms - fastest_lap if row.best_lap_ms else None,
            stints=[
                StintOut(**stint)
                for stint in data.stints.get((row.session_type, row.driver_id), ())
            ],
        )
        for row in clipped
    ]
    return sorted(
        found,
        key=lambda item: (
            item.long_run_pace_gap_ms is None,
            item.long_run_pace_gap_ms or 0,
            item.best_lap_gap_ms is None,
            item.best_lap_gap_ms or 0,
            item.driver.id,
        ),
    )


def latest_weather(reports: Sequence[SessionWeather]) -> WeatherOut | None:
    by_type = {report.session_type: report for report in reports}
    for session_type in reversed(SESSION_ORDER):
        if report := by_type.get(session_type):
            return WeatherOut(
                session=session_type,
                rainfall_share=report.rainfall_share,
                track_temp_c=report.track_temp_c,
                air_temp_c=report.air_temp_c,
                wet=report.wet,
            )
    return None


@router.get("/races/{season}/{round}/pace")
def race_pace(season: YearPath, round: RoundPath, db: DbSession, service: Predictions) -> RacePace:
    key = (season, round)
    context = service.context(db)
    race = find_race(db, season, round)
    if race is None and (
        context is None or all(known.key != key for known in context.history.races)
    ):
        raise HTTPException(status_code=NOT_FOUND, detail="Not Found")
    data = race_data(db, race, context, key)
    rows = data.telemetry.sessions
    driver_ids = {row.driver_id for row in rows}
    names = context.names if context else NO_NAMES
    drivers = driver_refs(db, driver_ids, names)
    teams = constructor_ids(db, race, context, key, driver_ids)
    constructors = constructor_refs(db, set(teams.values()), names)
    sessions = []
    for session_type in SESSION_ORDER:
        found = [row for row in rows if row.session_type == session_type]
        if found:
            sessions.append(
                SessionPace(
                    type=session_type,
                    drivers=session_drivers(found, data, drivers, teams, constructors),
                )
            )
    return RacePace(
        season=season,
        round=round,
        sessions=sessions,
        weather=latest_weather(data.telemetry.weather),
    )
