from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean, linear_regression, median
from typing import Protocol

SLOW_LAP_FACTOR = 1.07
LONG_RUN_MIN_LAPS = 5
WET_LAP_SHARE = 0.3
WET_COMPOUNDS = frozenset({"INTERMEDIATE", "WET"})
SAFETY_CAR_CATEGORY = "SafetyCar"
DEPLOYED = "DEPLOYED"
RED_FLAG = "RED"
RESTART_FLAGS = frozenset({"GREEN", "CLEAR"})
TRACK_SCOPE = "Track"


class Lap(Protocol):
    driver_number: int
    lap_number: int
    date_start: datetime | None
    lap_duration: float | None
    sector_1: float | None
    sector_2: float | None
    sector_3: float | None
    speed_trap: float | None
    is_pit_out_lap: bool


class Stint(Protocol):
    driver_number: int
    stint_number: int
    lap_start: int | None
    lap_end: int | None
    compound: str | None
    tyre_age_at_start: int | None


class WeatherSample(Protocol):
    rainfall: float | None
    track_temperature: float | None
    air_temperature: float | None


class ControlMessage(Protocol):
    date: datetime
    category: str | None
    flag: str | None
    scope: str | None
    message: str | None


@dataclass(frozen=True)
class Interruption:
    start: datetime
    end: datetime | None


@dataclass(frozen=True)
class StintPace:
    driver_number: int
    compound: str
    lap_times_ms: tuple[int, ...]
    intercept_ms: float
    slope_ms_per_lap: float

    @property
    def laps(self) -> int:
        return len(self.lap_times_ms)


@dataclass(frozen=True)
class LongRun:
    pace_ms: int
    deg_ms: float


@dataclass(frozen=True)
class BestTimes:
    best_lap_ms: int | None
    s1_ms: int | None
    s2_ms: int | None
    s3_ms: int | None
    speed_trap_kph: float | None


@dataclass(frozen=True)
class WeatherSummary:
    rainfall_share: float | None
    track_temp_c: float | None
    air_temp_c: float | None
    wet: bool


def to_ms(seconds: float) -> int:
    return round(seconds * 1000)


def interruptions(messages: Iterable[ControlMessage]) -> list[Interruption]:
    periods = []
    started = None
    for entry in sorted(messages, key=lambda item: item.date):
        deployed = entry.category == SAFETY_CAR_CATEGORY and DEPLOYED in (entry.message or "")
        if deployed or entry.flag == RED_FLAG:
            started = started or entry.date
        elif started and entry.flag in RESTART_FLAGS and entry.scope == TRACK_SCOPE:
            periods.append(Interruption(started, entry.date))
            started = None
    if started:
        periods.append(Interruption(started, None))
    return periods


def _is_interrupted(lap: Lap, periods: Sequence[Interruption]) -> bool:
    finished = lap.date_start + timedelta(seconds=lap.lap_duration or 0)
    return any(
        finished > period.start and (period.end is None or lap.date_start < period.end)
        for period in periods
    )


def green_laps(laps: Iterable[Lap], periods: Sequence[Interruption]) -> list[Lap]:
    return [
        lap
        for lap in laps
        if not lap.is_pit_out_lap
        and lap.date_start is not None
        and not _is_interrupted(lap, periods)
    ]


def without_slow_laps(laps: Sequence[Lap]) -> list[Lap]:
    if not laps:
        return []
    limit = median(lap.lap_duration for lap in laps) * SLOW_LAP_FACTOR
    return [lap for lap in laps if lap.lap_duration <= limit]


def _fit_stint(stint: Stint, laps: Sequence[Lap]) -> StintPace:
    first_age = stint.tyre_age_at_start or 0
    ages = [first_age + lap.lap_number - stint.lap_start for lap in laps]
    times = tuple(to_ms(lap.lap_duration) for lap in laps)
    slope, intercept = linear_regression(ages, times)
    return StintPace(stint.driver_number, stint.compound, times, intercept, slope)


def stint_paces(
    laps: Iterable[Lap], stints: Iterable[Stint], periods: Sequence[Interruption]
) -> list[StintPace]:
    timed = defaultdict(list)
    for lap in green_laps(laps, periods):
        if lap.lap_duration is not None:
            timed[lap.driver_number].append(lap)
    paces = []
    for stint in sorted(stints, key=lambda item: (item.driver_number, item.stint_number)):
        if stint.compound is None or stint.lap_start is None or stint.lap_end is None:
            continue
        in_stint = [
            lap
            for lap in timed[stint.driver_number]
            if stint.lap_start <= lap.lap_number <= stint.lap_end
        ]
        clean = without_slow_laps(in_stint)
        if len(clean) >= LONG_RUN_MIN_LAPS:
            paces.append(_fit_stint(stint, clean))
    return paces


def long_runs(paces: Sequence[StintPace]) -> dict[int, LongRun]:
    by_compound = defaultdict(list)
    for pace in paces:
        by_compound[pace.compound].extend(pace.lap_times_ms)
    compound_median = {compound: median(times) for compound, times in by_compound.items()}
    by_driver = defaultdict(list)
    for pace in paces:
        by_driver[pace.driver_number].append(pace)
    return {
        driver: LongRun(
            round(median(median(p.lap_times_ms) - compound_median[p.compound] for p in own)),
            median(p.slope_ms_per_lap for p in own),
        )
        for driver, own in by_driver.items()
    }


def _best_ms(values: Iterable[float | None]) -> int | None:
    best = min((value for value in values if value is not None), default=None)
    return None if best is None else to_ms(best)


def best_times(laps: Iterable[Lap], periods: Sequence[Interruption]) -> dict[int, BestTimes]:
    by_driver = defaultdict(list)
    for lap in green_laps(laps, periods):
        by_driver[lap.driver_number].append(lap)
    return {
        driver: BestTimes(
            _best_ms(lap.lap_duration for lap in own),
            _best_ms(lap.sector_1 for lap in own),
            _best_ms(lap.sector_2 for lap in own),
            _best_ms(lap.sector_3 for lap in own),
            max((lap.speed_trap for lap in own if lap.speed_trap is not None), default=None),
        )
        for driver, own in by_driver.items()
    }


def _mean(values: Iterable[float | None]) -> float | None:
    present = [value for value in values if value is not None]
    return fmean(present) if present else None


def wet_lap_share(stints: Iterable[Stint]) -> float:
    total = wet = 0
    for stint in stints:
        if stint.lap_start is None or stint.lap_end is None:
            continue
        length = max(stint.lap_end - stint.lap_start + 1, 0)
        total += length
        if stint.compound in WET_COMPOUNDS:
            wet += length
    return wet / total if total else 0.0


def weather_summary(
    samples: Sequence[WeatherSample], stints: Sequence[Stint]
) -> WeatherSummary | None:
    if not samples and not stints:
        return None
    rainfall_share = _mean(
        None if sample.rainfall is None else float(sample.rainfall > 0) for sample in samples
    )
    wet = bool(rainfall_share) or wet_lap_share(stints) >= WET_LAP_SHARE
    return WeatherSummary(
        rainfall_share,
        _mean(sample.track_temperature for sample in samples),
        _mean(sample.air_temperature for sample in samples),
        wet,
    )
