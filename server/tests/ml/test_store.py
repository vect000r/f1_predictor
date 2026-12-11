from datetime import date

from sqlalchemy import inspect, select

from predictor.ml import store

RACE = {
    "season": 2030,
    "round": 1,
    "date": date(2030, 3, 1),
    "name": "First Prix",
    "circuit_id": "ring",
    "has_sprint": False,
}


def entry(session, driver_id, position):
    return {
        "season": 2030,
        "round": 1,
        "session": session,
        "driver_id": driver_id,
        "constructor_id": "team",
        "status_class": store.FINISHED,
        "position": position,
    }


def test_store_has_the_planned_tables_and_is_rebuilt(tmp_path):
    path = tmp_path / "nested" / "history.sqlite"
    engine = store.create_store(path)
    with engine.begin() as connection:
        store.insert_rows(connection, store.races, [RACE])

    engine = store.create_store(path)

    assert set(inspect(engine).get_table_names()) == {
        "h_meta",
        "h_races",
        "h_drivers",
        "h_constructors",
        "h_entries",
        "h_pit_stats",
        "h_lap_stats",
    }
    with engine.connect() as connection:
        assert store.count_history(connection) == (0, 0, 0)


def test_replacing_race_rows_only_touches_that_session(tmp_path):
    engine = store.create_store(tmp_path / "history.sqlite")
    with engine.begin() as connection:
        store.insert_rows(
            connection,
            store.entries,
            [entry("race", "alpha", 1), entry("qualifying", "alpha", 3)],
        )
        store.replace_race_rows(
            connection, store.entries, 2030, 1, [entry("race", "alpha", 2)], session="race"
        )
        store.replace_race_rows(connection, store.entries, 2030, 1, [], session="qualifying")

        rows = connection.execute(
            select(store.entries.c.session, store.entries.c.position).order_by(
                store.entries.c.session
            )
        ).all()

    assert rows == [("qualifying", 3), ("race", 2)]


def test_meta_values_are_overwritten(tmp_path):
    engine = store.create_store(tmp_path / "history.sqlite")
    with engine.begin() as connection:
        store.write_meta(connection, {"built_at": "one"})
        store.write_meta(connection, {"built_at": "two"})

        assert connection.execute(select(store.meta)).all() == [("built_at", "two")]
