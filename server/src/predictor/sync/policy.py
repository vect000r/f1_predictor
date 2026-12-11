from dataclasses import dataclass
from datetime import timedelta

ZERO = timedelta(0)
LAST_HOUR = 23
COUNT_FIELDS = ("correction_days", "correction_rounds")


@dataclass(frozen=True)
class SyncPolicy:
    checkpoint_offsets: tuple[timedelta, ...] = (timedelta(hours=1), timedelta(hours=3))
    next_day_hour_utc: int = 6
    session_window: timedelta = timedelta(hours=72)
    practice_leads: tuple[timedelta, ...] = (
        timedelta(hours=28),
        timedelta(hours=24),
        timedelta(hours=4),
    )
    sprint_practice_lead: timedelta = timedelta(hours=5)
    missing_retry_interval: timedelta = timedelta(hours=1)
    in_season_schedule_refresh: timedelta = timedelta(hours=24)
    off_season_schedule_refresh: timedelta = timedelta(days=7)
    correction_days: int = 7
    correction_rounds: int = 2
    correction_interval: timedelta = timedelta(hours=24)
    full_resync_interval: timedelta = timedelta(days=7)
    model_refresh_interval: timedelta | None = None

    def __post_init__(self) -> None:
        intervals = (
            *self.checkpoint_offsets,
            self.session_window,
            *self.practice_leads,
            self.sprint_practice_lead,
            self.missing_retry_interval,
            self.in_season_schedule_refresh,
            self.off_season_schedule_refresh,
            self.correction_interval,
            self.full_resync_interval,
        )
        if not self.checkpoint_offsets or any(interval <= ZERO for interval in intervals):
            raise ValueError("checkpoint offsets and intervals must be positive")
        if not 0 <= self.next_day_hour_utc <= LAST_HOUR:
            raise ValueError("next_day_hour_utc must be between 0 and 23")
        if self.model_refresh_interval is not None and self.model_refresh_interval <= ZERO:
            raise ValueError("model_refresh_interval must be positive")
        for name in COUNT_FIELDS:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be an integer of at least 1")
