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
class History:
    races: tuple[RaceInfo, ...]
    entries: tuple[Entry, ...]

    @classmethod
    def of(cls, races: Iterable[RaceInfo], entries: Iterable[Entry]) -> "History":
        return cls(
            tuple(sorted(races, key=lambda race: race.key)),
            tuple(sorted(entries, key=entry_order)),
        )

    @cached_property
    def _entries_by_race(self) -> dict[RaceKey, list[Entry]]:
        grouped: dict[RaceKey, list[Entry]] = {}
        for entry in self.entries:
            grouped.setdefault(entry.key, []).append(entry)
        return grouped

    def entries_for(self, key: RaceKey) -> Sequence[Entry]:
        return self._entries_by_race.get(key, ())

    def before(self, target: RaceInfo) -> "History":
        return History(
            tuple(race for race in self.races if race.key < target.key),
            tuple(entry for entry in self.entries if entry.key < target.key),
        )

    def races_in_era(self, season: int, era_start_years: Sequence[int]) -> tuple[RaceInfo, ...]:
        era = era_of(season, era_start_years)
        return tuple(race for race in self.races if era_of(race.season, era_start_years) == era)
