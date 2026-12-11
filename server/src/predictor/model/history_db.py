from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy import Boolean, Date, Engine, and_, column, literal, select, table

from predictor.model import records
from predictor.model.records import Entry, History, RaceInfo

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


def read_history(engine: Engine) -> History:
    with engine.connect() as connection:
        race_rows = [RaceInfo(**row._asdict()) for row in connection.execute(select(*races.c))]
        entry_rows = [Entry(**row._asdict()) for row in connection.execute(entry_query())]
    return History.of(race_rows, entry_rows)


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
