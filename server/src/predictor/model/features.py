import math
from collections import defaultdict, deque
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace

import numpy as np

from predictor.model import records
from predictor.model.eras import era_of
from predictor.model.records import (
    NO_TELEMETRY,
    Entry,
    History,
    RaceInfo,
    SessionAggregate,
    Telemetry,
)
from predictor.model.telemetry import LONG_RUN_MIN_LAPS, PRACTICE_SESSIONS

FEATURE_SCHEMA_VERSION = 2
LONG_RUN_MAD_CLIP = 3

RACE_PRE = "race_pre"
RACE_POST = "race_post"
QUALI = "quali"

DRIVER_FORM_FEATURES = (
    "form_finish",
    "form_positions_gained",
    "form_points",
    "form_dnf_rate",
    "form_quali_position",
    "form_quali_gap_pct",
)
TEAMMATE_FEATURES = (
    "teammate_quali_gap_pct",
    "teammate_finish_share",
    "teammate_quali_share",
)
EXPERIENCE_FEATURES = ("career_starts", "team_starts", "is_rookie", "low_data")
TEAM_FEATURES = ("team_quali_gap_pct", "team_points_trend", "team_dnf_rate")
CIRCUIT_FEATURES = (
    "circuit_driver_finish",
    "circuit_team_finish",
    "circuit_overtaking_difficulty",
)
SEASON_FEATURES = ("championship_position",)
SECTOR_COLUMNS = {"sector_1_rank": "s1_ms", "sector_2_rank": "s2_ms", "sector_3_rank": "s3_ms"}
PRACTICE_FEATURES = (
    "long_run_rank",
    "long_run_gap_pct",
    "degradation_rank",
    "practice_gap_pct",
    "speed_trap_rank",
    *SECTOR_COLUMNS,
    "track_temp_c",
    "practice_rain_share",
)
WET_FEATURES = ("wet_form",)
QUALIFIED_FEATURES = (
    "quali_position",
    "quali_gap_pct",
    "quali_teammate_gap_pct",
    "grid",
    "grid_penalty_delta",
    "pit_lane_start",
)

PRE_FEATURES = (
    *DRIVER_FORM_FEATURES,
    *TEAMMATE_FEATURES,
    *EXPERIENCE_FEATURES,
    *TEAM_FEATURES,
    *CIRCUIT_FEATURES,
    *SEASON_FEATURES,
    *PRACTICE_FEATURES,
    *WET_FEATURES,
)
FEATURE_NAMES = {
    RACE_PRE: PRE_FEATURES,
    RACE_POST: (*PRE_FEATURES, *QUALIFIED_FEATURES),
    QUALI: PRE_FEATURES,
}

ROOKIE_STARTS = 5
SETTLED_TEAM_STARTS = 3
TREND_RACES = 5
ROOKIE_FORM_PENALTY = {
    "form_finish": -2.0,
    "form_positions_gained": 0.5,
    "form_points": 1.0,
    "form_dnf_rate": -0.05,
    "form_quali_position": -2.0,
    "form_quali_gap_pct": -0.3,
}
ROOKIE_LIMITS = {
    "form_finish": (1.0, math.inf),
    "form_points": (0.0, math.inf),
    "form_dnf_rate": (0.0, 1.0),
    "form_quali_position": (1.0, math.inf),
    "form_quali_gap_pct": (0.0, math.inf),
}

CLASSIFIED = (records.FINISHED, records.LAPPED)
TOOK_PART = (records.FINISHED, records.LAPPED, records.DNF)
NOT_STARTED = (records.DNS, records.DNQ)
NAN = float("nan")


@dataclass(frozen=True)
class FeatureParams:
    era_start_years: Sequence[int]
    form_half_life_races: float


@dataclass(frozen=True)
class FeatureMatrix:
    driver_ids: tuple[str, ...]
    X: np.ndarray
    low_data: list[bool]


@dataclass
class Mean:
    total: float = 0.0
    weight: float = 0.0

    def add(self, value: float, decay: float = 1.0) -> None:
        self.total *= decay
        self.weight *= decay
        if not math.isnan(value):
            self.total += value
            self.weight += 1.0

    @property
    def value(self) -> float:
        return self.total / self.weight if self.weight else NAN


def mean_map() -> defaultdict[str, Mean]:
    return defaultdict(Mean)


@dataclass
class DriverState:
    form: defaultdict[str, Mean] = field(default_factory=mean_map)
    teammate_gap: Mean = field(default_factory=Mean)
    finish_duels: Mean = field(default_factory=Mean)
    quali_duels: Mean = field(default_factory=Mean)
    wet_duels: Mean = field(default_factory=Mean)
    starts: int = 0
    team_starts: defaultdict[str, int] = field(default_factory=lambda: defaultdict(int))


@dataclass
class TeamState:
    quali_gap: Mean = field(default_factory=Mean)
    dnf: Mean = field(default_factory=Mean)
    points: deque[float] = field(default_factory=lambda: deque(maxlen=TREND_RACES))
    driver_form: defaultdict[str, Mean] = field(default_factory=mean_map)


@dataclass(frozen=True)
class Weekend:
    race: Mapping[str, Entry]
    sprint: Mapping[str, Entry]
    quali: Mapping[str, Entry]
    pole_ms: int | None

    @classmethod
    def of(cls, entries: Sequence[Entry]) -> "Weekend":
        sessions: dict[str, dict[str, Entry]] = defaultdict(dict)
        for entry in entries:
            sessions[entry.session][entry.driver_id] = entry
        quali = sessions[records.QUALIFYING]
        times = [entry.q_best_ms for entry in quali.values() if entry.q_best_ms]
        return cls(
            sessions[records.RACE], sessions[records.SPRINT], quali, min(times, default=None)
        )

    def constructors(self) -> dict[str, str]:
        return {
            driver_id: entry.constructor_id
            for session in (self.sprint, self.quali, self.race)
            for driver_id, entry in session.items()
        }

    def points(self, driver_id: str) -> float:
        return sum(
            session[driver_id].points or 0.0
            for session in (self.race, self.sprint)
            if driver_id in session
        )

    def quali_gap(self, driver_id: str) -> float:
        entry = self.quali.get(driver_id)
        return gap_pct(entry.q_best_ms if entry else None, self.pole_ms)

    def teammate_gap(self, driver_id: str, mates: Sequence[str]) -> float:
        entry = self.quali.get(driver_id)
        times = [self.quali[mate].q_best_ms for mate in mates if mate in self.quali]
        best = min((time for time in times if time), default=None)
        return gap_pct(entry.q_best_ms if entry else None, best)


def gap_pct(time_ms: int | None, reference_ms: int | None) -> float:
    if not time_ms or not reference_ms:
        return NAN
    return (time_ms - reference_ms) / reference_ms * 100


def number(value: float | None) -> float:
    return NAN if value is None else float(value)


def finish_position(entry: Entry | None) -> float:
    if entry is None or entry.status_class not in TOOK_PART:
        return NAN
    return number(entry.position)


def dnf_flag(entry: Entry | None) -> float:
    if entry is None or entry.status_class not in TOOK_PART:
        return NAN
    return float(entry.status_class == records.DNF)


def positions_gained(entry: Entry | None, field_size: int) -> float:
    finish = finish_position(entry)
    if math.isnan(finish) or entry.grid is None:
        return NAN
    return (entry.grid or field_size) - finish


def finish_duel(own: Entry | None, other: Entry | None) -> int:
    if own is None or other is None or not own.position or not other.position:
        return 0
    if own.status_class not in CLASSIFIED or other.status_class not in CLASSIFIED:
        return 0
    return 1 if own.position < other.position else -1


def rookie_value(name: str, team_mean: float) -> float:
    value = team_mean - ROOKIE_FORM_PENALTY[name]
    lowest, highest = ROOKIE_LIMITS.get(name, (-math.inf, math.inf))
    return value if math.isnan(value) else min(max(value, lowest), highest)


def slope(values: Sequence[float]) -> float:
    if len(values) < 2:
        return NAN
    middle = (len(values) - 1) / 2
    spread = sum((index - middle) ** 2 for index in range(len(values)))
    return sum((index - middle) * value for index, value in enumerate(values)) / spread


def smallest(values: Sequence[float]) -> float:
    return min((value for value in values if not math.isnan(value)), default=NAN)


def known(value: float | None) -> bool:
    return value is not None and not math.isnan(value)


def clip_to_spread(values: Mapping[str, float]) -> dict[str, float]:
    if not values:
        return {}
    middle = float(np.median(list(values.values())))
    spread = float(np.median([abs(value - middle) for value in values.values()]))
    if not spread:
        return dict(values)
    reach = LONG_RUN_MAD_CLIP * spread
    return {
        driver_id: min(max(value, middle - reach), middle + reach)
        for driver_id, value in values.items()
    }


def clip_long_runs(rows: Sequence[SessionAggregate]) -> list[SessionAggregate]:
    long_enough = [row for row in rows if row.long_run_laps >= LONG_RUN_MIN_LAPS]
    clipped = {
        name: clip_to_spread(
            {
                row.driver_id: getattr(row, name)
                for row in long_enough
                if getattr(row, name) is not None
            }
        )
        for name in ("long_run_pace_ms", "long_run_deg_ms")
    }
    return [
        replace(row, **{name: values.get(row.driver_id) for name, values in clipped.items()})
        for row in rows
    ]


def by_session(rows: Sequence[SessionAggregate]) -> dict[str, list[SessionAggregate]]:
    sessions: defaultdict[str, list[SessionAggregate]] = defaultdict(list)
    for row in rows:
        sessions[row.session_type].append(row)
    return sessions


def best_of(
    rows: Sequence[SessionAggregate],
    value: Callable[[SessionAggregate], float | None],
    pick: Callable[[float, float], float] = min,
) -> dict[str, float]:
    best: dict[str, float] = {}
    for row in rows:
        found = value(row)
        if known(found):
            best[row.driver_id] = pick(best.get(row.driver_id, found), found)
    return best


def ranks(
    values: Mapping[str, float], entrants: Collection[str], highest_first: bool = False
) -> dict[str, float]:
    sign = -1 if highest_first else 1
    field_values = {
        driver_id: sign * value for driver_id, value in values.items() if driver_id in entrants
    }
    return {
        driver_id: 1.0 + sum(other < value for other in field_values.values())
        for driver_id, value in field_values.items()
    }


def long_run_averages(
    sessions: Sequence[Sequence[SessionAggregate]],
) -> tuple[dict[str, float], dict[str, float]]:
    gaps: defaultdict[str, Mean] = defaultdict(Mean)
    wear: defaultdict[str, Mean] = defaultdict(Mean)
    for rows in sessions:
        clipped = clip_long_runs(rows)
        reference = min((row.best_lap_ms for row in rows if row.best_lap_ms), default=None)
        paces = [row.long_run_pace_ms for row in clipped if row.long_run_pace_ms is not None]
        for row in clipped:
            if reference and row.long_run_pace_ms is not None:
                gaps[row.driver_id].add((row.long_run_pace_ms - min(paces)) / reference * 100)
            if row.long_run_deg_ms is not None:
                wear[row.driver_id].add(row.long_run_deg_ms)
    return (
        {driver_id: mean.value for driver_id, mean in gaps.items()},
        {driver_id: mean.value for driver_id, mean in wear.items()},
    )


def average(values: Sequence[float | None]) -> float:
    present = [value for value in values if known(value)]
    return sum(present) / len(present) if present else NAN


def practice_features(
    telemetry: Telemetry, entrants: Collection[str], mode: str
) -> dict[str, dict[str, float]]:
    sessions = by_session(telemetry.sessions)
    practice = [sessions[name] for name in PRACTICE_SESSIONS if name in sessions]
    rows = [row for session in practice for row in session]
    gaps, wear = long_run_averages(practice)
    lap_gaps: dict[str, float] = {}
    for session in practice:
        fastest = min((row.best_lap_ms for row in session if row.best_lap_ms), default=None)
        for row in session:
            gap = gap_pct(row.best_lap_ms, fastest)
            if known(gap):
                lap_gaps[row.driver_id] = min(lap_gaps.get(row.driver_id, gap), gap)
    values = {
        "long_run_rank": ranks(gaps, entrants),
        "long_run_gap_pct": gaps,
        "degradation_rank": ranks(wear, entrants),
        "practice_gap_pct": lap_gaps,
        "speed_trap_rank": ranks(
            best_of(rows, lambda row: row.speed_trap_kph, max), entrants, highest_first=True
        ),
    }
    qualifying = sessions.get(records.QUALIFYING, []) if mode == RACE_POST else []
    for name, column in SECTOR_COLUMNS.items():
        times = best_of(qualifying, lambda row, column=column: getattr(row, column))
        times = times or best_of(rows, lambda row, column=column: getattr(row, column))
        values[name] = ranks(times, entrants)
    weather = [report for report in telemetry.weather if report.session_type in PRACTICE_SESSIONS]
    shared = {
        "track_temp_c": average([report.track_temp_c for report in weather]),
        "practice_rain_share": average([report.rainfall_share for report in weather]),
    }
    return {
        driver_id: {name: found.get(driver_id, NAN) for name, found in values.items()} | shared
        for driver_id in entrants
    }


def was_wet_race(telemetry: Telemetry) -> bool:
    return any(report.wet and report.session_type == records.RACE for report in telemetry.weather)


class FeatureState:
    def __init__(self, params: FeatureParams) -> None:
        self._params = params
        self._decay = 0.5 ** (1 / params.form_half_life_races)
        self._drivers: defaultdict[str, DriverState] = defaultdict(DriverState)
        self._teams: defaultdict[tuple[str, int], TeamState] = defaultdict(TeamState)
        self._circuit_drivers: defaultdict[tuple[str, str], Mean] = defaultdict(Mean)
        self._circuit_teams: defaultdict[tuple[str, str], Mean] = defaultdict(Mean)
        self._circuit_overtaking: defaultdict[str, Mean] = defaultdict(Mean)
        self._season: int | None = None
        self._standings: dict[str, tuple[float, int]] = {}
        self._latest_entrants: dict[str, str] = {}

    def add(
        self, race: RaceInfo, entries: Sequence[Entry], telemetry: Telemetry = NO_TELEMETRY
    ) -> None:
        if not entries:
            return
        weekend = Weekend.of(entries)
        constructors = weekend.constructors()
        wet = was_wet_race(telemetry)
        teams: defaultdict[str, list[str]] = defaultdict(list)
        for driver_id, constructor_id in constructors.items():
            teams[constructor_id].append(driver_id)
        era = era_of(race.season, self._params.era_start_years)
        for constructor_id, drivers in teams.items():
            team = self._teams[(constructor_id, era)]
            self._add_team(team, weekend, drivers)
            for driver_id in drivers:
                mates = [other for other in drivers if other != driver_id]
                self._add_driver(driver_id, constructor_id, weekend, mates, team)
                if wet:
                    self._add_wet_duels(driver_id, weekend, mates)
                self._add_circuit(race.circuit_id, constructor_id, weekend.race.get(driver_id))
        self._add_standings(race.season, weekend, constructors)
        self._latest_entrants = constructors

    def matrix(
        self,
        target: RaceInfo,
        entries: Sequence[Entry],
        mode: str,
        telemetry: Telemetry = NO_TELEMETRY,
    ) -> FeatureMatrix:
        names = FEATURE_NAMES[mode]
        weekend = Weekend.of(entries)
        entrants = {
            driver_id: entry.constructor_id for driver_id, entry in weekend.quali.items()
        } or self._latest_entrants
        driver_ids = tuple(sorted(entrants))
        positions = self._championship_positions(target.season)
        practice = practice_features(telemetry, driver_ids, mode)
        rows = []
        low_data = []
        for driver_id in driver_ids:
            constructor_id = entrants[driver_id]
            values = self._history_features(driver_id, constructor_id, target)
            values["championship_position"] = positions.get(driver_id, NAN)
            values |= practice[driver_id]
            if mode == RACE_POST:
                mates = [
                    other
                    for other, team in entrants.items()
                    if team == constructor_id and other != driver_id
                ]
                values |= qualified_features(driver_id, weekend, mates, len(driver_ids))
            rows.append([values[name] for name in names])
            low_data.append(bool(values["low_data"]))
        X = np.array(rows, dtype=np.float64).reshape(len(driver_ids), len(names))
        return FeatureMatrix(driver_ids, X, low_data)

    def _add_team(self, team: TeamState, weekend: Weekend, drivers: Sequence[str]) -> None:
        team.quali_gap.add(
            smallest([weekend.quali_gap(driver_id) for driver_id in drivers]), self._decay
        )
        raced = [weekend.race[driver_id] for driver_id in drivers if driver_id in weekend.race]
        if not raced:
            return
        for entry in raced:
            team.dnf.add(dnf_flag(entry))
        team.points.append(sum(weekend.points(driver_id) for driver_id in drivers))

    def _add_driver(
        self,
        driver_id: str,
        constructor_id: str,
        weekend: Weekend,
        mates: Sequence[str],
        team: TeamState,
    ) -> None:
        driver = self._drivers[driver_id]
        race = weekend.race.get(driver_id)
        quali = weekend.quali.get(driver_id)
        raced = race is not None or driver_id in weekend.sprint
        observed = {
            "form_finish": finish_position(race),
            "form_positions_gained": positions_gained(race, len(weekend.race)),
            "form_points": weekend.points(driver_id) if raced else NAN,
            "form_dnf_rate": dnf_flag(race),
            "form_quali_position": number(quali.position) if quali else NAN,
            "form_quali_gap_pct": weekend.quali_gap(driver_id),
        }
        for name, value in observed.items():
            driver.form[name].add(value, self._decay)
            team.driver_form[name].add(value)
        driver.teammate_gap.add(weekend.teammate_gap(driver_id, mates), self._decay)
        for mate in mates:
            other = weekend.race.get(mate)
            if beats := finish_duel(race, other):
                driver.finish_duels.add(float(beats > 0))
            other = weekend.quali.get(mate)
            if quali and other and quali.position and other.position:
                driver.quali_duels.add(float(quali.position < other.position))
        if race and race.status_class not in NOT_STARTED:
            driver.starts += 1
            driver.team_starts[constructor_id] += 1

    def _add_wet_duels(self, driver_id: str, weekend: Weekend, mates: Sequence[str]) -> None:
        for mate in mates:
            if beats := finish_duel(weekend.race.get(driver_id), weekend.race.get(mate)):
                self._drivers[driver_id].wet_duels.add(float(beats > 0), self._decay)

    def _add_circuit(self, circuit_id: str, constructor_id: str, entry: Entry | None) -> None:
        finish = finish_position(entry)
        if math.isnan(finish):
            return
        self._circuit_drivers[(entry.driver_id, circuit_id)].add(finish)
        self._circuit_teams[(constructor_id, circuit_id)].add(finish)
        if entry.grid and entry.status_class in CLASSIFIED:
            self._circuit_overtaking[circuit_id].add(abs(entry.grid - finish))

    def _add_standings(
        self, season: int, weekend: Weekend, constructors: Mapping[str, str]
    ) -> None:
        if season != self._season:
            self._season = season
            self._standings = {}
        for driver_id in constructors:
            if driver_id not in weekend.race and driver_id not in weekend.sprint:
                continue
            points, wins = self._standings.get(driver_id, (0.0, 0))
            race = weekend.race.get(driver_id)
            won = race is not None and race.position == 1 and race.status_class in CLASSIFIED
            self._standings[driver_id] = (points + weekend.points(driver_id), wins + won)

    def _championship_positions(self, season: int) -> dict[str, float]:
        if season != self._season:
            return {}
        return {
            driver_id: 1.0 + sum(other > score for other in self._standings.values())
            for driver_id, score in self._standings.items()
        }

    def _history_features(
        self, driver_id: str, constructor_id: str, target: RaceInfo
    ) -> dict[str, float]:
        driver = self._drivers.get(driver_id) or DriverState()
        era = era_of(target.season, self._params.era_start_years)
        team = self._teams.get((constructor_id, era)) or TeamState()
        starts = driver.starts
        team_starts = driver.team_starts.get(constructor_id, 0)
        rookie = starts < ROOKIE_STARTS
        low_data = rookie or team_starts < SETTLED_TEAM_STARTS
        values = {name: driver.form.get(name, Mean()).value for name in DRIVER_FORM_FEATURES}
        if low_data:
            for name, value in values.items():
                if math.isnan(value):
                    values[name] = rookie_value(name, team.driver_form.get(name, Mean()).value)
        circuit = target.circuit_id
        return values | {
            "teammate_quali_gap_pct": driver.teammate_gap.value,
            "teammate_finish_share": driver.finish_duels.value,
            "teammate_quali_share": driver.quali_duels.value,
            "wet_form": driver.wet_duels.value,
            "career_starts": float(starts),
            "team_starts": float(team_starts),
            "is_rookie": float(rookie),
            "low_data": float(low_data),
            "team_quali_gap_pct": team.quali_gap.value,
            "team_points_trend": slope(team.points),
            "team_dnf_rate": team.dnf.value,
            "circuit_driver_finish": self._circuit_drivers.get((driver_id, circuit), Mean()).value,
            "circuit_team_finish": self._circuit_teams.get((constructor_id, circuit), Mean()).value,
            "circuit_overtaking_difficulty": self._circuit_overtaking.get(circuit, Mean()).value,
        }


def qualified_features(
    driver_id: str, weekend: Weekend, mates: Sequence[str], field_size: int
) -> dict[str, float]:
    quali = weekend.quali.get(driver_id)
    race = weekend.race.get(driver_id)
    position = number(quali.position) if quali else NAN
    grid = race.grid if race else None
    pit_lane = grid == 0
    start = NAN if grid is None else float(grid or field_size)
    return {
        "quali_position": position,
        "quali_gap_pct": weekend.quali_gap(driver_id),
        "quali_teammate_gap_pct": weekend.teammate_gap(driver_id, mates),
        "grid": start,
        "grid_penalty_delta": start - position,
        "pit_lane_start": NAN if grid is None else float(pit_lane),
    }


def build_matrix(
    history: History, target: RaceInfo, mode: str, params: FeatureParams
) -> FeatureMatrix:
    state = FeatureState(params)
    for race in history.races:
        if race.key >= target.key:
            break
        state.add(race, history.entries_for(race.key), history.telemetry_for(race.key))
    return state.matrix(
        target, history.entries_for(target.key), mode, history.telemetry_for(target.key)
    )


def build_all(
    history: History, mode: str, params: FeatureParams
) -> Iterator[tuple[RaceInfo, FeatureMatrix]]:
    state = FeatureState(params)
    for race in history.races:
        entries = history.entries_for(race.key)
        telemetry = history.telemetry_for(race.key)
        yield race, state.matrix(race, entries, mode, telemetry)
        state.add(race, entries, telemetry)
