from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import PositiveFloat, PositiveInt, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "sqlite:///./var/app.db"
    static_dir: Path | None = None
    min_season: int = 2026
    sync_enabled: bool = False
    sync_interval_minutes: int = 60
    sync_startup_delay_seconds: int = 10
    user_agent: str = "GridPredictor/1.0"
    jolpica_base_url: str = "https://api.jolpi.ca/ergast/f1"
    openf1_base_url: str = "https://api.openf1.org/v1"
    http_timeout_seconds: PositiveFloat = 10
    http_max_attempts: PositiveInt = 3
    jolpica_max_per_second: PositiveInt = 3
    jolpica_max_per_hour: PositiveInt = 400
    openf1_max_per_second: PositiveInt = 2
    openf1_max_per_minute: PositiveInt = 25
    qualifying_duration_minutes: int = 60
    sprint_duration_minutes: int = 60
    race_duration_minutes: int = 120
    race_form_window: PositiveInt = 5
    model_dir: Path = Path("./var/models")
    model_release_repo: str = "vect000r/f1_predictor"
    model_refresh_hours: PositiveInt = 24
    model_max_bytes: PositiveInt = 60_000_000
    ml_history_start: PositiveInt = 1996
    jolpica_dump_url: str = "https://api.jolpi.ca/data/dumps/download/"
    ml_dump_max_bytes: PositiveInt = 100_000_000
    ml_era_start_years: list[int] = [1998, 2009, 2014, 2017, 2022, 2026]
    ml_form_half_life_races: PositiveFloat = 6
    ml_simulations: PositiveInt = 10_000
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value


@lru_cache
def get_settings() -> Settings:
    return Settings()
