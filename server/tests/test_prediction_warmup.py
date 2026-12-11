from contextlib import nullcontext

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from factories import make_sync_run
from predictor import main
from predictor.api.warmup import warm_predictions
from predictor.db.models import SessionResult
from predictor.inference.service import PredictionService
from predictor.settings import Settings
from serving_world import (
    LAST_RESULT_ROUND,
    NEXT_TAG,
    add_season,
    exported_bundle,
    install,
    model_client,
    model_dir,
)

__all__ = ["exported_bundle", "model_client", "model_dir"]

HISTORY_URL = "/api/predictions/championship/history"


@pytest.fixture
def season(db):
    return add_season(db)


@pytest.fixture
def warm(model_client, db):
    model_client.app.state.session_factory = lambda: nullcontext(db)
    return lambda: warm_predictions(model_client.app)


@pytest.fixture
def simulated(monkeypatch):
    rounds = []
    simulate = PredictionService._simulate_season

    def counting(self, replay, context, season, after_round, *arguments):
        rounds.append(after_round)
        return simulate(self, replay, context, season, after_round, *arguments)

    monkeypatch.setattr(PredictionService, "_simulate_season", counting)
    return rounds


def restart(client):
    del client.app.state.prediction_service


def history(client):
    response = client.get(HISTORY_URL)
    assert response.status_code == 200, response.text
    return response.json()


ALL_ROUNDS = list(range(1, LAST_RESULT_ROUND + 1))


def test_title_history_is_ready_before_the_first_request(model_client, season, warm, simulated):
    warm()
    assert simulated == ALL_ROUNDS
    simulated.clear()

    assert history(model_client)["state"] == "available"
    assert simulated == []


def test_a_cold_load_after_a_restart_and_a_new_sync_simulates_nothing(
    model_client, db, season, simulated
):
    first = history(model_client)
    simulated.clear()
    restart(model_client)
    make_sync_run(db)

    assert history(model_client) == first
    assert simulated == []


def test_a_corrected_result_recomputes_only_the_rounds_it_affects(
    model_client, db, season, warm, simulated
):
    warm()
    simulated.clear()
    corrected = season[LAST_RESULT_ROUND]
    race_session = next(item for item in corrected.sessions if item.kind == "race")
    result = db.scalars(
        select(SessionResult).where(SessionResult.session_id == race_session.id)
    ).first()
    result.grid += 1
    db.flush()
    make_sync_run(db)

    warm()

    assert simulated == [LAST_RESULT_ROUND]


def test_a_new_model_is_simulated_again(
    model_client, season, warm, simulated, exported_bundle, model_dir
):
    warm()
    simulated.clear()
    install(exported_bundle, model_dir, NEXT_TAG)

    warm()

    assert simulated == ALL_ROUNDS
    assert [path.name for path in (model_dir / "title_odds").iterdir()] == [NEXT_TAG]


def test_a_failed_warmup_is_logged_and_does_not_raise(model_client, warm, monkeypatch, caplog):
    def broken(*arguments):
        raise RuntimeError("secret detail")

    monkeypatch.setattr("predictor.api.warmup.read_championship_history", broken)

    warm()

    assert "prediction warmup failed: RuntimeError" in caplog.text
    assert "secret detail" not in caplog.text


def test_every_sync_cycle_is_followed_by_a_warmup(monkeypatch, database_url):
    calls = []

    class Runner:
        def run_cycle(self):
            calls.append("sync")

        def close(self):
            pass

    class Scheduler:
        def __init__(self, run_cycle, *timing):
            self._run_cycle = run_cycle

        def start(self):
            self._run_cycle()

        async def stop(self):
            pass

    monkeypatch.setattr(main, "create_sync_runner", lambda settings: Runner())
    monkeypatch.setattr(main, "SyncScheduler", Scheduler)
    monkeypatch.setattr(main, "warm_predictions", lambda app: calls.append("warm"))
    settings = Settings(_env_file=None, database_url=database_url, sync_enabled=True)

    with TestClient(main.create_app(settings)):
        pass

    assert calls == ["sync", "warm"]
