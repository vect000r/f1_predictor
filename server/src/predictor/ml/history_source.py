from pathlib import Path

from sqlalchemy import and_, create_engine, literal, select

from predictor.ml import store
from predictor.model.records import Entry, History, RaceInfo


def entry_query():
    entries, pits, laps = store.entries, store.pit_stats, store.lap_stats

    def same_race_entry(table):
        return and_(
            table.c.season == entries.c.season,
            table.c.round == entries.c.round,
            table.c.driver_id == entries.c.driver_id,
            entries.c.session == literal(store.SESSION_RACE),
        )

    return select(
        entries.c.season,
        entries.c.round,
        entries.c.session,
        entries.c.driver_id,
        entries.c.constructor_id,
        entries.c.grid,
        entries.c.position,
        entries.c.status_class,
        entries.c.laps,
        entries.c.points,
        entries.c.q_best_ms,
        pits.c.stops.label("pit_stops"),
        laps.c.clean_median_ms,
    ).select_from(
        entries.outerjoin(pits, same_race_entry(pits)).outerjoin(laps, same_race_entry(laps))
    )


def load_history(path: Path) -> History:
    if not path.is_file():
        raise FileNotFoundError(path)
    engine = create_engine(f"sqlite:///{path}")
    try:
        with engine.connect() as connection:
            races = [
                RaceInfo(**row._asdict())
                for row in connection.execute(
                    select(
                        store.races.c.season,
                        store.races.c.round,
                        store.races.c.date,
                        store.races.c.circuit_id,
                        store.races.c.has_sprint,
                    )
                )
            ]
            entries = [Entry(**row._asdict()) for row in connection.execute(entry_query())]
    finally:
        engine.dispose()
    return History.of(races, entries)
