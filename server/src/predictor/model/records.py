from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cached_property

from predictor.model.eras import era_of

QUALIFYING = "qualifying"
SPRINT = "sprint"
RACE = "race"

FINISHED = "finished"
LAPPED = "lapped"
DNF = "dnf"
DNS = "dns"
DSQ = "dsq"
DNQ = "dnq"

RaceKey = tuple[int, int]


@dataclass(frozen=True)
class RaceInfo:
    season: int
    round: int
    date: date
    circuit_id: str
    has_sprint: bool

    @property
    def key(self) -> RaceKey:
        return (self.season, self.round)


@dataclass(frozen=True)
class Entry:
    season: int
    round: int
    session: str
    driver_id: str
    constructor_id: str
    grid: int | None = None
    position: int | None = None
    status_class: str = FINISHED
    laps: int | None = None
    points: float | None = None
    q_best_ms: int | None = None
    pit_stops: int | None = None
    clean_median_ms: int | None = None

    @property
    def key(self) -> RaceKey:
        return (self.season, self.round)


def entry_order(entry: Entry) -> tuple[int, int, str, str]:
    return (entry.season, entry.round, entry.session, entry.driver_id)


@dataclass(frozen=True)
class SessionAggregate:
    season: int
    round: int
    session_type: str
    driver_id: str
    best_lap_ms: int | None = None
    s1_ms: int | None = None
    s2_ms: int | None = None
    s3_ms: int | None = None
    speed_trap_kph: float | None = None
    long_run_pace_ms: float | None = None
    long_run_deg_ms: float | None = None
    long_run_laps: int = 0

    @property
    def key(self) -> RaceKey:
        return (self.season, self.round)


@dataclass(frozen=True)
class SessionWeather:
    season: int
    round: int
    session_type: str
    rainfall_share: float | None = None
    track_temp_c: float | None = None
    air_temp_c: float | None = None
    wet: bool = False

    @property
    def key(self) -> RaceKey:
        return (self.season, self.round)


@dataclass(frozen=True)
class Telemetry:
    sessions: tuple[SessionAggregate, ...] = ()
    weather: tuple[SessionWeather, ...] = ()


NO_TELEMETRY = Telemetry()


def aggregate_order(row: SessionAggregate) -> tuple[int, int, str, str]:
    return (row.season, row.round, row.session_type, row.driver_id)


def weather_order(row: SessionWeather) -> tuple[int, int, str]:
    return (row.season, row.round, row.session_type)


@dataclass(frozen=True)
class History:
    races: tuple[RaceInfo, ...]
    entries: tuple[Entry, ...]
    aggregates: tuple[SessionAggregate, ...] = ()
    weather: tuple[SessionWeather, ...] = ()

    @classmethod
    def of(
        cls,
        races: Iterable[RaceInfo],
        entries: Iterable[Entry],
        aggregates: Iterable[SessionAggregate] = (),
        weather: Iterable[SessionWeather] = (),
    ) -> "History":
        return cls(
            tuple(sorted(races, key=lambda race: race.key)),
            tuple(sorted(entries, key=entry_order)),
            tuple(sorted(aggregates, key=aggregate_order)),
            tuple(sorted(weather, key=weather_order)),
        )

    @cached_property
    def _entries_by_race(self) -> dict[RaceKey, list[Entry]]:
        grouped: dict[RaceKey, list[Entry]] = {}
        for entry in self.entries:
            grouped.setdefault(entry.key, []).append(entry)
        return grouped

    def entries_for(self, key: RaceKey) -> Sequence[Entry]:
        return self._entries_by_race.get(key, ())

    @cached_property
    def _telemetry_by_race(self) -> dict[RaceKey, Telemetry]:
        sessions: dict[RaceKey, list[SessionAggregate]] = {}
        weather: dict[RaceKey, list[SessionWeather]] = {}
        for row in self.aggregates:
            sessions.setdefault(row.key, []).append(row)
        for report in self.weather:
            weather.setdefault(report.key, []).append(report)
        return {
            key: Telemetry(tuple(sessions.get(key, ())), tuple(weather.get(key, ())))
            for key in sessions.keys() | weather.keys()
        }

    def telemetry_for(self, key: RaceKey) -> Telemetry:
        return self._telemetry_by_race.get(key, NO_TELEMETRY)

    def before(self, target: RaceInfo) -> "History":
        return History(
            tuple(race for race in self.races if race.key < target.key),
            tuple(entry for entry in self.entries if entry.key < target.key),
            tuple(row for row in self.aggregates if row.key < target.key),
            tuple(report for report in self.weather if report.key < target.key),
        )

    def races_in_era(self, season: int, era_start_years: Sequence[int]) -> tuple[RaceInfo, ...]:
        era = era_of(season, era_start_years)
        return tuple(race for race in self.races if era_of(race.season, era_start_years) == era)
