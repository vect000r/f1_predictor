from sqlalchemy import insert

from factories import make_constructor, make_driver, make_race, make_result
from predictor.db.models import PracticeAggregate, SessionWeatherSummary
from predictor.ml import telemetry_store
from serving_world import SEASON, TAG, exported_bundle, model_client, model_dir

__all__ = ["exported_bundle", "model_client", "model_dir"]

STINT = {
    "compound": "SOFT",
    "laps": 8,
    "intercept_ms": 91_000.0,
    "slope_ms_per_lap": 40.0,
    "tyre_age_start": 2,
    "tyre_age_end": 9,
}


def add_app_pace(db):
    team = make_constructor(db)
    race = make_race(db, 2031, 1)
    for position, (driver_id, best, pace) in enumerate(
        [("slow_one", 90_500, 200.0), ("fast_one", 90_000, -100.0), ("lap_only", 90_900, None)], 1
    ):
        driver = make_driver(db, driver_id)
        make_result(db, race, "qualifying", driver, team, position)
        db.add(
            PracticeAggregate(
                race_id=race.id,
                session_type="practice_2",
                driver_id=driver_id,
                best_lap_ms=best,
                long_run_pace_ms=pace,
                long_run_deg_ms=None if pace is None else 40.0,
                stints=[] if pace is None else [STINT],
            )
        )
    for session_type, wet in (("practice_2", False), ("race", True)):
        db.add(
            SessionWeatherSummary(
                race_id=race.id, session_type=session_type, track_temp_c=31.5, wet=wet
            )
        )
    db.flush()


def test_pace_comes_from_the_app_tables(client, db):
    add_app_pace(db)

    body = client.get("/api/races/2031/1/pace").json()

    assert (body["season"], body["round"]) == (2031, 1)
    (practice,) = body["sessions"]
    assert practice["type"] == "practice_2"
    fast, slow, lap_only = practice["drivers"]
    assert fast["driver"]["id"] == "fast_one"
    assert fast["constructor"] == {"id": "team_a", "name": "Team A"}
    assert (fast["long_run_pace_gap_ms"], fast["best_lap_gap_ms"]) == (0, 0)
    assert (slow["long_run_pace_gap_ms"], slow["best_lap_gap_ms"]) == (300, 500)
    assert slow["deg_ms_per_lap"] == 40
    assert slow["stints"] == [STINT]
    assert (lap_only["long_run_pace_gap_ms"], lap_only["stints"]) == (None, [])
    assert body["weather"] == {
        "session": "race",
        "rainfall_share": None,
        "track_temp_c": 31.5,
        "air_temp_c": None,
        "wet": True,
    }


def test_a_race_without_data_has_no_sessions(client, db):
    make_race(db, 2031, 1)

    body = client.get("/api/races/2031/1/pace").json()

    assert body == {"season": 2031, "round": 1, "sessions": [], "weather": None}


def test_an_unknown_race_is_not_found(client, db):
    make_race(db, 2031, 1, cancelled=True)

    assert client.get("/api/races/2031/1/pace").status_code == 404
    assert client.get("/api/races/2031/9/pace").status_code == 404


def test_past_seasons_come_from_the_model_bundle(model_client, model_dir):
    engine = telemetry_store.open_store(model_dir / TAG / "history.sqlite")
    with engine.begin() as connection:
        connection.execute(
            insert(telemetry_store.sessions),
            {
                "session_key": 1,
                "season": SEASON,
                "round": 1,
                "session_type": "practice_1",
                "date_start": "x",
            },
        )
        connection.execute(
            insert(telemetry_store.driver_session),
            {"session_key": 1, "driver_id": "d0", "best_lap_ms": 90_000, "long_run_pace_ms": 5},
        )
        connection.execute(
            insert(telemetry_store.stint_pace), {"session_key": 1, "driver_id": "d0", **STINT}
        )
    engine.dispose()

    body = model_client.get(f"/api/races/{SEASON}/1/pace").json()

    (practice,) = body["sessions"]
    (driver,) = practice["drivers"]
    assert (practice["type"], driver["driver"]["id"]) == ("practice_1", "d0")
    assert driver["long_run_pace_gap_ms"] == 0
    assert driver["stints"] == [STINT]
    assert body["weather"] is None
