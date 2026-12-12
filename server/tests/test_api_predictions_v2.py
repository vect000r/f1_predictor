import pytest

from factories import make_sync_run
from ml.synthetic import DRIVERS
from predictor.api.routes import predictions
from predictor.inference.store import ModelStore
from serving_world import (
    CUTOFF_ROUND,
    LAST_RESULT_ROUND,
    NEXT_TAG,
    OPEN_ROUND,
    QUALIFIED_ROUND,
    SEASON,
    TAG,
    add_season,
    exported_bundle,
    install,
    model_client,
    model_dir,
)

__all__ = ["exported_bundle", "model_client", "model_dir"]

PROBABILITIES = ("p_win", "p_podium", "p_points", "p_dnf", "expected_position", "low_data")
RACE_ENDPOINTS = ("race", "qualifying", "teammates")
SEASON_ENDPOINTS = ("championship", "championship/history")


@pytest.fixture
def season(db):
    return add_season(db)


def get(client, endpoint, **params):
    response = client.get(f"/api/predictions/{endpoint}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def race_at(client, endpoint, round_number):
    return get(client, endpoint, season=SEASON, round=round_number)


def total(rows, key):
    return sum(row[key] for row in rows)


def test_an_open_race_has_calibrated_probabilities_before_qualifying(model_client, season):
    body = race_at(model_client, "race", OPEN_ROUND)

    assert (body["state"], body["basis"]) == ("upcoming", "model_pre_qualifying")
    assert body["in_sample"] is False
    assert body["model"] == {
        "tag": TAG,
        "created_at": "2034-02-03T00:00:00Z",
        "data_cutoff_season": SEASON,
        "data_cutoff_round": CUTOFF_ROUND,
        "objective": "lambdarank",
    }
    assert body["calibration"] == {
        "brier_win": 0.04,
        "brier_podium": 0.09,
        "log_loss_win": 0.15,
        "races": 40,
    }
    assert body["backtest"]["races"] == 40
    entries = body["entries"]
    assert len(entries) == len(DRIVERS)
    assert [e["predicted_position"] for e in entries] == list(range(1, len(DRIVERS) + 1))
    assert [e["expected_position"] for e in entries] == sorted(
        e["expected_position"] for e in entries
    )
    assert total(entries, "p_win") == pytest.approx(1, abs=0.01)
    assert total(entries, "p_podium") == pytest.approx(3, abs=0.01)
    assert all(e["actual_position"] is None for e in entries)


@pytest.mark.parametrize(
    ("round_number", "in_sample"), [(CUTOFF_ROUND, True), (LAST_RESULT_ROUND, False)]
)
def test_completed_races_say_whether_the_model_saw_them(
    model_client, season, round_number, in_sample
):
    body = race_at(model_client, "race", round_number)

    assert (body["state"], body["in_sample"]) == ("completed", in_sample)
    assert sorted(e["actual_position"] for e in body["entries"]) == list(range(1, 9))


def test_the_same_request_gives_the_same_numbers_after_a_restart(model_client, season):
    first = race_at(model_client, "race", OPEN_ROUND)
    del model_client.app.state.prediction_service

    assert race_at(model_client, "race", OPEN_ROUND) == first


def test_qualifying_prediction_ranks_pole_chances(model_client, season):
    body = race_at(model_client, "qualifying", OPEN_ROUND)

    assert (body["state"], body["unavailable_reason"]) == ("upcoming", None)
    assert body["model"]["tag"] == TAG
    assert total(body["entries"], "p_pole") == pytest.approx(1, abs=0.01)
    assert all(e["p_top10"] == 1 for e in body["entries"])


def test_a_finished_qualifying_shows_the_actual_order(model_client, season):
    body = race_at(model_client, "qualifying", QUALIFIED_ROUND)
    race = race_at(model_client, "race", QUALIFIED_ROUND)

    assert (race["state"], race["basis"]) == ("upcoming", "model_post_qualifying")
    assert body["state"] == "completed"
    assert sorted(e["actual_position"] for e in body["entries"]) == list(range(1, 9))


def test_teammates_are_compared_per_constructor(model_client, season):
    body = race_at(model_client, "teammates", OPEN_ROUND)

    assert [t["constructor"]["id"] for t in body["teams"]] == [f"team{i}" for i in range(4)]
    first = body["teams"][0]
    assert [d["id"] for d in first["drivers"]] == ["ada", "bo"]
    assert sum(first["season_h2h"].values()) == LAST_RESULT_ROUND
    assert all(0 <= t["p_a_ahead"] <= 1 and 0 <= t["quali_p_a_ahead"] <= 1 for t in body["teams"])


def test_championship_has_title_odds_for_drivers_and_constructors(model_client, season):
    body = get(model_client, "championship", season=SEASON)

    assert (body["basis"], body["after_round"]) == ("model", LAST_RESULT_ROUND)
    assert total(body["entries"], "p_title") == pytest.approx(1, abs=0.01)
    assert total(body["entries"], "p_top3") == pytest.approx(3, abs=0.01)
    assert all(
        e["points_p10"] <= e["expected_points"] <= e["points_p90"]
        for e in body["entries"]
        if e["points_p10"] < e["points_p90"]
    )
    assert len(body["constructors"]) == 4
    assert total(body["constructors"], "p_title") == pytest.approx(1, abs=0.01)
    assert all(c["expected_points"] >= c["current_points"] for c in body["constructors"])


def test_title_history_has_one_entry_per_completed_round(model_client, season):
    body = get(model_client, "championship/history", season=SEASON)

    assert body["state"] == "available"
    assert [r["after_round"] for r in body["rounds"]] == list(range(1, LAST_RESULT_ROUND + 1))
    shown = [{d["driver_id"] for d in r["drivers"]} for r in body["rounds"]]
    assert all(drivers == shown[0] for drivers in shown)
    for driver_id in shown[0]:
        assert any(
            d["p_title"] >= 0.001
            for r in body["rounds"]
            for d in r["drivers"]
            if d["driver_id"] == driver_id
        )


def test_title_history_omits_drivers_who_never_had_a_chance(model_client, season, monkeypatch):
    everyone = get(model_client, "championship/history", season=SEASON)
    best = {}
    for entry in (d for r in everyone["rounds"] for d in r["drivers"]):
        best[entry["driver_id"]] = max(best.get(entry["driver_id"], 0), entry["p_title"])
    threshold = max(best.values())
    monkeypatch.setattr(predictions, "NEGLIGIBLE_TITLE_CHANCE", threshold)
    del model_client.app.state.prediction_service

    body = get(model_client, "championship/history", season=SEASON)

    expected = {driver for driver, chance in best.items() if chance >= threshold}
    assert len(expected) < len(best)
    for entry in body["rounds"]:
        assert {d["driver_id"] for d in entry["drivers"]} == expected


def test_a_driver_the_bundle_has_never_seen_is_marked_low_data(model_client, db):
    add_season(db, (*DRIVERS, "newcomer"))

    entries = race_at(model_client, "race", OPEN_ROUND)["entries"]

    assert {e["driver"]["id"] for e in entries if e["low_data"]} == {"newcomer"}


def test_a_new_sync_run_refreshes_cached_predictions(model_client, db, season):
    before = get(model_client, "championship", season=SEASON)
    race = season[QUALIFIED_ROUND]
    race.cancelled = True
    db.flush()

    assert get(model_client, "championship", season=SEASON) == before
    make_sync_run(db)

    after = get(model_client, "championship", season=SEASON)
    assert after["remaining_races"] == before["remaining_races"] - 1


def test_a_new_model_tag_replaces_cached_predictions(
    model_client, exported_bundle, model_dir, season
):
    assert race_at(model_client, "race", OPEN_ROUND)["model"]["tag"] == TAG

    install(exported_bundle, model_dir, NEXT_TAG)

    assert race_at(model_client, "race", OPEN_ROUND)["model"]["tag"] == NEXT_TAG


def test_a_bundle_with_an_unreadable_history_falls_back_to_v1(model_client, model_dir, season):
    (model_dir / TAG / "history.sqlite").write_bytes(b"not a database")

    assert race_at(model_client, "race", OPEN_ROUND)["model"] is None


def test_without_a_model_the_existing_endpoints_answer_as_before(client, tmp_path, season):
    client.app.state.model_store = ModelStore(tmp_path / "none")

    race = race_at(client, "race", OPEN_ROUND)
    championship = get(client, "championship", season=SEASON)

    assert (race["basis"], race["model"], race["calibration"]) == ("form", None, None)
    assert all(entry[key] is None for entry in race["entries"] for key in PROBABILITIES)
    assert (championship["basis"], championship["constructors"]) == ("v1", [])
    assert all(entry["p_title"] is None for entry in championship["entries"])


@pytest.mark.parametrize("endpoint", ["qualifying", "teammates", "championship/history"])
def test_without_a_model_the_new_endpoints_are_unavailable(client, tmp_path, season, endpoint):
    client.app.state.model_store = ModelStore(tmp_path / "none")

    body = get(client, endpoint, season=SEASON)

    assert (body["state"], body["unavailable_reason"]) == ("unavailable", "no_model")


@pytest.mark.parametrize(
    ("endpoint", "reason"),
    [("qualifying", "no_races"), ("teammates", "no_races"), ("championship/history", "no_data")],
)
def test_an_empty_database_is_unavailable(model_client, db, endpoint, reason):
    assert get(model_client, endpoint)["unavailable_reason"] == reason


@pytest.mark.parametrize("endpoint", RACE_ENDPOINTS)
@pytest.mark.parametrize(
    ("params", "status"),
    [
        ({"round": 1}, 422),
        ({"season": "next"}, 422),
        ({"season": SEASON, "round": 0}, 422),
        ({"season": SEASON, "round": 42}, 404),
        ({"season": 1999, "round": 1}, 404),
    ],
)
def test_bad_race_requests_are_rejected(model_client, season, endpoint, params, status):
    response = model_client.get(f"/api/predictions/{endpoint}", params=params)

    assert response.status_code == status


@pytest.mark.parametrize("endpoint", SEASON_ENDPOINTS)
@pytest.mark.parametrize(("year", "status"), [("next", 422), (2099, 404), (1999, 404)])
def test_bad_season_requests_are_rejected(model_client, season, endpoint, year, status):
    response = model_client.get(f"/api/predictions/{endpoint}", params={"season": year})

    assert response.status_code == status
