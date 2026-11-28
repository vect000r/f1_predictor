from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class SyncPolicy:
    checkpoint_offsets: tuple[timedelta, ...] = (timedelta(hours=1), timedelta(hours=3))
    next_day_hour_utc: int = 6
    session_window: timedelta = timedelta(hours=72)
    missing_retry_interval: timedelta = timedelta(hours=1)
    in_season_schedule_refresh: timedelta = timedelta(hours=24)
    off_season_schedule_refresh: timedelta = timedelta(days=7)
    correction_days: int = 7
    correction_rounds: int = 2
    correction_interval: timedelta = timedelta(hours=24)
    full_resync_interval: timedelta = timedelta(days=7)
