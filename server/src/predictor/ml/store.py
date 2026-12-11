from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    Connection,
    Date,
    Engine,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    distinct,
    func,
    select,
)
from sqlalchemy.dialects.sqlite import insert

SESSION_QUALIFYING = "qualifying"
SESSION_SPRINT = "sprint"
SESSION_RACE = "race"

FINISHED = "finished"
LAPPED = "lapped"
DNF = "dnf"
DNS = "dns"
DSQ = "dsq"
DNQ = "dnq"

metadata = MetaData()


def race_key_columns() -> list[Column]:
    return [
        Column("season", Integer, primary_key=True),
        Column("round", Integer, primary_key=True),
    ]


meta = Table(
    "h_meta",
    metadata,
    Column("key", String, primary_key=True),
    Column("value", String, nullable=False),
)

races = Table(
    "h_races",
    metadata,
    *race_key_columns(),
    Column("date", Date, nullable=False),
    Column("name", String, nullable=False),
    Column("circuit_id", String, nullable=False),
    Column("has_sprint", Boolean, nullable=False),
)

drivers = Table(
    "h_drivers",
    metadata,
    Column("id", String, primary_key=True),
    Column("code", String),
    Column("given_name", String, nullable=False),
    Column("family_name", String, nullable=False),
    Column("date_of_birth", Date),
)

constructors = Table(
    "h_constructors",
    metadata,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
)

entries = Table(
    "h_entries",
    metadata,
    *race_key_columns(),
    Column("session", String, primary_key=True),
    Column("driver_id", String, primary_key=True),
    Column("constructor_id", String, nullable=False),
    Column("car_number", Integer),
    Column("grid", Integer),
    Column("position", Integer),
    Column("status_class", String, nullable=False),
    Column("laps", Integer),
    Column("points", Float),
    Column("q_best_ms", Integer),
)

pit_stats = Table(
    "h_pit_stats",
    metadata,
    *race_key_columns(),
    Column("driver_id", String, primary_key=True),
    Column("stops", Integer, nullable=False),
    Column("total_ms", Integer, nullable=False),
)

lap_stats = Table(
    "h_lap_stats",
    metadata,
    *race_key_columns(),
    Column("driver_id", String, primary_key=True),
    Column("laps", Integer, nullable=False),
    Column("median_ms", Integer, nullable=False),
    Column("clean_median_ms", Integer),
    Column("best_ms", Integer, nullable=False),
)


def create_store(path: Path) -> Engine:
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}")
    metadata.drop_all(engine)
    metadata.create_all(engine)
    return engine


def insert_rows(connection: Connection, table: Table, rows: Iterable[Mapping[str, Any]]) -> None:
    batch = list(rows)
    if batch:
        connection.execute(table.insert(), batch)


def insert_missing(connection: Connection, table: Table, rows: Iterable[Mapping[str, Any]]) -> None:
    batch = list(rows)
    if batch:
        connection.execute(insert(table).on_conflict_do_nothing(), batch)


def replace_race_rows(
    connection: Connection,
    table: Table,
    season: int,
    round_number: int,
    rows: Iterable[Mapping[str, Any]],
    session: str | None = None,
) -> None:
    batch = list(rows)
    if not batch:
        return
    delete = table.delete().where(table.c.season == season, table.c.round == round_number)
    if session is not None:
        delete = delete.where(table.c.session == session)
    connection.execute(delete)
    insert_rows(connection, table, batch)


def write_meta(connection: Connection, values: Mapping[str, str]) -> None:
    statement = insert(meta)
    statement = statement.on_conflict_do_update(
        index_elements=[meta.c.key], set_={"value": statement.excluded.value}
    )
    connection.execute(statement, [{"key": key, "value": value} for key, value in values.items()])


def count_history(connection: Connection) -> tuple[int, int, int]:
    seasons = connection.scalar(select(func.count(distinct(races.c.season))))
    race_count = connection.scalar(select(func.count()).select_from(races))
    entry_count = connection.scalar(select(func.count()).select_from(entries))
    return seasons, race_count, entry_count
