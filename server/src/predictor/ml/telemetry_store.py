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


def carry_over(source: Path, target: Path) -> None:
    source_engine = create_engine(f"sqlite:///{source}")
    present = set(inspect(source_engine).get_table_names())
    source_engine.dispose()
    engine = open_store(target)
    with engine.connect() as connection:
        connection.execute(text("ATTACH DATABASE :path AS previous"), {"path": str(source)})
        for table in metadata.sorted_tables:
            if table.name in present:
                columns = ", ".join(column.name for column in table.columns)
                connection.execute(
                    text(
                        f"INSERT INTO main.{table.name} ({columns}) "
                        f"SELECT {columns} FROM previous.{table.name}"
                    )
                )
        connection.commit()
        connection.execute(text("DETACH DATABASE previous"))
    engine.dispose()
