from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    Connection,
    Engine,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    inspect,
    select,
    text,
)

from predictor.model.telemetry import PRACTICE_SESSIONS

metadata = MetaData()

sessions = Table(
    "t_sessions",
    metadata,
    Column("session_key", Integer, primary_key=True),
    Column("season", Integer, nullable=False),
    Column("round", Integer, nullable=False),
    Column("session_type", String, nullable=False),
    Column("date_start", String, nullable=False),
)

driver_session = Table(
    "t_driver_session",
    metadata,
    Column("session_key", Integer, primary_key=True),
    Column("driver_id", String, primary_key=True),
    Column("best_lap_ms", Integer),
    Column("s1_ms", Integer),
    Column("s2_ms", Integer),
    Column("s3_ms", Integer),
    Column("speed_trap_kph", Float),
    Column("long_run_pace_ms", Integer),
    Column("long_run_deg_ms", Float),
)

stint_pace = Table(
    "t_stint_pace",
    metadata,
    Column("session_key", Integer, nullable=False, index=True),
    Column("driver_id", String, nullable=False),
    Column("compound", String, nullable=False),
    Column("laps", Integer, nullable=False),
    Column("intercept_ms", Float, nullable=False),
    Column("slope_ms_per_lap", Float, nullable=False),
    Column("tyre_age_start", Integer, nullable=False),
    Column("tyre_age_end", Integer, nullable=False),
)

weather = Table(
    "t_weather",
    metadata,
    Column("session_key", Integer, primary_key=True),
    Column("rainfall_share", Float),
    Column("track_temp_c", Float),
    Column("air_temp_c", Float),
    Column("wet", Boolean, nullable=False),
)


def open_store(path: Path) -> Engine:
    engine = create_engine(f"sqlite:///{path}")
    metadata.create_all(engine)
    return engine


def done_session_keys(connection: Connection) -> set[int]:
    return set(connection.scalars(select(sessions.c.session_key)))


def replace_session(
    connection: Connection,
    session_row: Mapping[str, Any],
    rows: Mapping[Table, Sequence[Mapping[str, Any]]],
) -> None:
    key = session_row["session_key"]
    for table in metadata.sorted_tables:
        connection.execute(table.delete().where(table.c.session_key == key))
    connection.execute(sessions.insert(), [dict(session_row)])
    for table, batch in rows.items():
        if batch:
            connection.execute(table.insert(), list(batch))


def columns_by_table(path: Path) -> dict[str, set[str]]:
    engine = create_engine(f"sqlite:///{path}")
    inspector = inspect(engine)
    found = {
        name: {column["name"] for column in inspector.get_columns(name)}
        for name in inspector.get_table_names()
    }
    engine.dispose()
    return found


def carry_over(source: Path, target: Path) -> None:
    present = columns_by_table(source)
    old_practice = (
        stint_pace.name in present
        and stint_pace.c.tyre_age_start.name not in present[stint_pace.name]
    )
    practice = ", ".join(f"'{name}'" for name in PRACTICE_SESSIONS)
    kept = (
        " WHERE session_key IN (SELECT session_key FROM previous.t_sessions "
        f"WHERE session_type NOT IN ({practice}))"
        if old_practice
        else ""
    )
    engine = open_store(target)
    with engine.connect() as connection:
        connection.execute(text("ATTACH DATABASE :path AS previous"), {"path": str(source)})
        for table in metadata.sorted_tables:
            if table.name in present:
                columns = ", ".join(
                    column.name for column in table.columns if column.name in present[table.name]
                )
                connection.execute(
                    text(
                        f"INSERT INTO main.{table.name} ({columns}) "
                        f"SELECT {columns} FROM previous.{table.name}{kept}"
                    )
                )
        connection.commit()
        connection.execute(text("DETACH DATABASE previous"))
    engine.dispose()
