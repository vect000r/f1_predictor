from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy import Boolean, Date, Engine, and_, column, func, inspect, literal, select, table

from predictor.model import records
from predictor.model.records import (
    Entry,
    History,
    RaceInfo,
    RaceKey,
    SessionAggregate,
    SessionWeather,
    Telemetry,
)

races = table(
    "h_races",
    column("season"),
    column("round"),
    column("date", Date),
    column("circuit_id"),
    column("has_sprint", Boolean),
)
entries = table(
    "h_entries",
    column("season"),
    column("round"),
    column("session"),
    column("driver_id"),
    column("constructor_id"),
    column("grid"),
    column("position"),
    column("status_class"),
    column("laps"),
    column("points"),
    column("q_best_ms"),
)
pit_stats = table(
    "h_pit_stats", column("season"), column("round"), column("driver_id"), column("stops")
)
lap_stats = table(
    "h_lap_stats",
    column("season"),
    column("round"),
    column("driver_id"),
    column("clean_median_ms"),
)
drivers = table(
    "h_drivers", column("id"), column("code"), column("given_name"), column("family_name")
)
constructors = table("h_constructors", column("id"), column("name"))
telemetry_sessions = table(
    "t_sessions", column("session_key"), column("season"), column("round"), column("session_type")
)
driver_sessions = table(
    "t_driver_session",
    column("session_key"),
    column("driver_id"),
    column("best_lap_ms"),
    column("s1_ms"),
    column("s2_ms"),
    column("s3_ms"),
    column("speed_trap_kph"),
    column("long_run_pace_ms"),
    column("long_run_deg_ms"),
)
stint_paces = table(
    "t_stint_pace",
    column("session_key"),
    column("driver_id"),
    column("compound"),
    column("laps"),
    column("intercept_ms"),
    column("slope_ms_per_lap"),
    column("tyre_age_start"),
    column("tyre_age_end"),
)
session_weather = table(
    "t_weather",
    column("session_key"),
    column("rainfall_share"),
    column("track_temp_c"),
    column("air_temp_c"),
    column("wet", Boolean),
)


@dataclass(frozen=True)
class DriverName:
    code: str | None
    given_name: str
    family_name: str


@dataclass(frozen=True)
class Names:
    drivers: Mapping[str, DriverName]
    constructors: Mapping[str, str]


def entry_query():
    def same_race_entry(stats):
        return and_(
            stats.c.season == entries.c.season,
            stats.c.round == entries.c.round,
            stats.c.driver_id == entries.c.driver_id,
            entries.c.session == literal(records.RACE),
        )

    return select(
        *entries.c,
        pit_stats.c.stops.label("pit_stops"),
        lap_stats.c.clean_median_ms,
    ).select_from(
        entries.outerjoin(pit_stats, same_race_entry(pit_stats)).outerjoin(
            lap_stats, same_race_entry(lap_stats)
        )
    )


def has_telemetry(engine: Engine) -> bool:
    return inspect(engine).has_table(telemetry_sessions.name)


def aggregate_query():
    laps = (
        select(
            stint_paces.c.session_key,
            stint_paces.c.driver_id,
            func.sum(stint_paces.c.laps).label("long_run_laps"),
        )
        .group_by(stint_paces.c.session_key, stint_paces.c.driver_id)
        .subquery()
    )
    return select(
        telemetry_sessions.c.season,
        telemetry_sessions.c.round,
        telemetry_sessions.c.session_type,
        *(item for item in driver_sessions.c if item.name != "session_key"),
        func.coalesce(laps.c.long_run_laps, 0).label("long_run_laps"),
    ).select_from(
        driver_sessions.join(
            telemetry_sessions,
            telemetry_sessions.c.session_key == driver_sessions.c.session_key,
        ).outerjoin(
            laps,
            and_(
                laps.c.session_key == driver_sessions.c.session_key,
                laps.c.driver_id == driver_sessions.c.driver_id,
            ),
        )
    )


def weather_query():
    return select(
        telemetry_sessions.c.season,
        telemetry_sessions.c.round,
        telemetry_sessions.c.session_type,
        *(item for item in session_weather.c if item.name != "session_key"),
    ).select_from(
        session_weather.join(
            telemetry_sessions,
            telemetry_sessions.c.session_key == session_weather.c.session_key,
        )
    )


def of_race(query, key: RaceKey):
    season, round_number = key
    return query.where(
        telemetry_sessions.c.season == season, telemetry_sessions.c.round == round_number
    )


def stint_query():
    return select(
        telemetry_sessions.c.session_type,
        *(item for item in stint_paces.c if item.name != "session_key"),
    ).select_from(
        stint_paces.join(
            telemetry_sessions,
            telemetry_sessions.c.session_key == stint_paces.c.session_key,
        )
    )


def read_race_telemetry(
    engine: Engine, key: RaceKey
) -> tuple[Telemetry, dict[tuple[str, str], list[dict]]]:
    stints: dict[tuple[str, str], list[dict]] = {}
    if not has_telemetry(engine):
        return Telemetry(), stints
    with engine.connect() as connection:
        sessions = tuple(
            SessionAggregate(**row._asdict())
            for row in connection.execute(of_race(aggregate_query(), key))
        )
        weather = tuple(
            SessionWeather(**row._asdict())
            for row in connection.execute(of_race(weather_query(), key))
        )
        for row in connection.execute(of_race(stint_query(), key)):
            values = row._asdict()
            group = (values.pop("session_type"), values.pop("driver_id"))
            stints.setdefault(group, []).append(values)
    return Telemetry(sessions, weather), stints


def read_history(engine: Engine) -> History:
    with engine.connect() as connection:
        race_rows = [RaceInfo(**row._asdict()) for row in connection.execute(select(*races.c))]
        entry_rows = [Entry(**row._asdict()) for row in connection.execute(entry_query())]
        aggregates, weather = [], []
        if has_telemetry(engine):
            aggregates = [
                SessionAggregate(**row._asdict()) for row in connection.execute(aggregate_query())
            ]
            weather = [
                SessionWeather(**row._asdict()) for row in connection.execute(weather_query())
            ]
    return History.of(race_rows, entry_rows, aggregates, weather)


def read_names(engine: Engine) -> Names:
    with engine.connect() as connection:
        driver_names = {
            row.id: DriverName(row.code, row.given_name, row.family_name)
            for row in connection.execute(select(*drivers.c))
        }
        constructor_names = {
            row.id: row.name for row in connection.execute(select(*constructors.c))
        }
    return Names(driver_names, constructor_names)
