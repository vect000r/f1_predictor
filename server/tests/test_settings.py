from pathlib import Path

import pytest
from pydantic import ValidationError

from predictor.domain import RESULT_SESSION_KINDS, DataSource, SessionKind
from predictor.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def test_defaults_match_the_plan():
    settings = Settings(_env_file=None)

    assert settings.min_season == 2026
    assert settings.sync_enabled is False
    assert settings.database_url == "sqlite:///./var/app.db"
    assert settings.user_agent == "GridPredictor/1.0"
    assert settings.static_dir is None
    assert settings.log_level == "INFO"
    assert (settings.jolpica_max_per_second, settings.jolpica_max_per_hour) == (3, 400)
    assert (settings.openf1_max_per_second, settings.openf1_max_per_minute) == (2, 25)
    assert settings.http_timeout_seconds == 10
    assert settings.http_max_attempts == 3
    assert settings.sync_interval_minutes == 60
    assert settings.sync_startup_delay_seconds == 10
    assert settings.race_form_window == 5


def test_session_durations_default_to_plan_values():
    settings = Settings(_env_file=None)

    assert settings.qualifying_duration_minutes == 60
    assert settings.sprint_duration_minutes == 60
    assert settings.race_duration_minutes == 120


def test_environment_overrides(monkeypatch):
    monkeypatch.setenv("MIN_SEASON", "2030")
    monkeypatch.setenv("SYNC_ENABLED", "true")
    monkeypatch.setenv("STATIC_DIR", "/srv/web")

    settings = Settings(_env_file=None)

    assert settings.min_season == 2030
    assert settings.sync_enabled is True
    assert settings.static_dir == Path("/srv/web")


def test_empty_static_dir_stays_unset(monkeypatch):
    monkeypatch.setenv("STATIC_DIR", "")

    assert Settings(_env_file=None).static_dir is None


def test_log_level_is_upper_cased(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "debug")

    assert Settings(_env_file=None).log_level == "DEBUG"


def test_invalid_log_level_is_rejected(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "verbose")

    with pytest.raises(ValidationError, match="log_level"):
        Settings(_env_file=None)


POSITIVE_SETTINGS = [
    "jolpica_max_per_second",
    "jolpica_max_per_hour",
    "openf1_max_per_second",
    "openf1_max_per_minute",
    "http_max_attempts",
    "race_form_window",
    "http_timeout_seconds",
]


@pytest.mark.parametrize("name", POSITIVE_SETTINGS)
@pytest.mark.parametrize("value", ["0", "-1"])
def test_non_positive_values_fail_at_startup(monkeypatch, name, value):
    monkeypatch.setenv(name.upper(), value)

    with pytest.raises(ValidationError, match=name):
        Settings(_env_file=None)


def test_env_file_is_read(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("MIN_SEASON=2031\nUNKNOWN_SETTING=1\n")

    assert Settings(_env_file=env_file).min_season == 2031


def test_get_settings_is_cached(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()
    try:
        assert get_settings() is get_settings()
    finally:
        get_settings.cache_clear()


def test_session_kinds():
    assert RESULT_SESSION_KINDS == (
        SessionKind.QUALIFYING,
        SessionKind.SPRINT,
        SessionKind.RACE,
    )
    assert SessionKind.SPRINT_QUALIFYING == "sprint_qualifying"
    assert {source.value for source in DataSource} == {"jolpica", "openf1"}
