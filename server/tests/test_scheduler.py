import asyncio
import functools
import logging
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import predictor.main as main_module
from predictor.main import create_app
from predictor.settings import Settings
from predictor.sync.scheduler import SyncScheduler

TICK = 0.01
WAIT = 2.0


def run_async(test):
    @functools.wraps(test)
    def wrapper(*args, **kwargs):
        asyncio.run(test(*args, **kwargs))

    return wrapper


async def until(condition):
    for _ in range(int(WAIT / TICK)):
        if condition():
            return
        await asyncio.sleep(TICK)
    raise AssertionError("condition not reached")


@run_async
async def test_the_scheduler_runs_after_the_delay_and_repeats():
    calls = []
    scheduler = SyncScheduler(lambda: calls.append(1), TICK, TICK)

    scheduler.start()
    await until(lambda: len(calls) >= 3)
    await scheduler.stop()


@run_async
async def test_nothing_runs_before_the_startup_delay():
    calls = []
    scheduler = SyncScheduler(lambda: calls.append(1), TICK, WAIT)

    scheduler.start()
    await asyncio.sleep(TICK * 5)
    await scheduler.stop()

    assert calls == []


@run_async
async def test_an_exception_is_logged_and_does_not_stop_the_loop(caplog):
    calls = []

    def failing():
        calls.append(1)
        raise RuntimeError("secret detail")

    scheduler = SyncScheduler(failing, TICK, TICK)
    with caplog.at_level(logging.WARNING):
        scheduler.start()
        await until(lambda: len(calls) >= 2)
        await scheduler.stop()

    assert "sync cycle failed: RuntimeError" in caplog.messages
    assert "secret detail" not in caplog.text


def test_an_overlapping_cycle_is_skipped(caplog):
    calls = []
    scheduler = SyncScheduler(lambda: calls.append(1), TICK, TICK)
    scheduler._lock.acquire()

    with caplog.at_level(logging.INFO):
        scheduler._run_once()

    assert calls == []
    assert any("skipped" in message for message in caplog.messages)


@run_async
async def test_stop_ends_the_loop():
    calls = []
    scheduler = SyncScheduler(lambda: calls.append(1), TICK, TICK)
    scheduler.start()
    await until(lambda: calls)

    await scheduler.stop()
    seen = len(calls)
    await asyncio.sleep(TICK * 5)

    assert len(calls) == seen


@pytest.fixture
def started(monkeypatch):
    calls = []
    monkeypatch.setattr(SyncScheduler, "start", lambda self: calls.append(1))
    return calls


@pytest.fixture
def sync_env(monkeypatch):
    monkeypatch.setenv("SYNC_ENABLED", "true")


def test_the_client_fixture_app_has_sync_disabled_even_with_the_environment_on(
    sync_env, started, client
):
    assert client.app.state.settings.sync_enabled is False
    assert started == []


class FakeRunner:
    def __init__(self):
        self.closed = False

    def run_cycle(self):
        return None

    def close(self):
        self.closed = True


def build_app(database_url, enabled):
    settings = Settings(_env_file=None, database_url=database_url, sync_enabled=enabled)
    app = create_app(settings)
    dispose = Mock(wraps=app.state.engine.dispose)
    app.state.engine.dispose = dispose
    return app, dispose


def test_the_lifespan_starts_nothing_when_sync_is_disabled(monkeypatch, started, database_url):
    created = []
    monkeypatch.setattr(main_module, "create_sync_runner", lambda s: created.append(s))
    app, dispose = build_app(database_url, enabled=False)

    with TestClient(app):
        pass

    assert (created, started) == ([], [])
    dispose.assert_called_once()


def test_the_lifespan_starts_and_stops_the_scheduler_when_sync_is_enabled(
    monkeypatch, database_url
):
    runner = FakeRunner()
    events = []
    monkeypatch.setattr(main_module, "create_sync_runner", lambda settings: runner)
    monkeypatch.setattr(SyncScheduler, "start", lambda self: events.append("start"))
    app, dispose = build_app(database_url, enabled=True)

    with TestClient(app):
        assert events == ["start"]
        assert runner.closed is False

    assert runner.closed is True
    dispose.assert_called_once()


def test_the_scheduler_gets_the_configured_timings(monkeypatch, database_url):
    seen = []
    original = SyncScheduler.__init__

    def spy(self, run_cycle, interval_seconds, startup_delay_seconds):
        seen.append((interval_seconds, startup_delay_seconds))
        original(self, run_cycle, interval_seconds, startup_delay_seconds)

    monkeypatch.setattr(main_module, "create_sync_runner", lambda settings: FakeRunner())
    monkeypatch.setattr(SyncScheduler, "__init__", spy)
    app, _ = build_app(database_url, enabled=True)

    with TestClient(app):
        pass

    settings = app.state.settings
    assert seen == [(settings.sync_interval_minutes * 60, settings.sync_startup_delay_seconds)]
