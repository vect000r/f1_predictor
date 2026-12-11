import hashlib
import logging
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from predictor.inference.cache import LruCache
from predictor.inference.store import LoadedModel, ModelStore
from predictor.inference.title_store import TitleStore
from predictor.model import records
from predictor.model.app_history import merge_with_app_history
from predictor.model.championship_sim import (
    ChampionshipForecast,
    RoundForecast,
    simulate_championship,
)
from predictor.model.features import (
    FEATURE_NAMES,
    QUALI,
    RACE_POST,
    RACE_PRE,
    FeatureMatrix,
    FeatureParams,
    FeatureState,
    finish_duel,
)
from predictor.model.history_db import Names, read_history, read_names
from predictor.model.points import PointsScheme
from predictor.model.records import Entry, History, RaceInfo, RaceKey
from predictor.model.simulate import Simulation, draw_races, simulate
from predictor.season import latest_sync

logger = logging.getLogger(__name__)

QUALIFYING_CUT = 10
SEED_BYTES = 8
TEAMMATES = 2


@dataclass(frozen=True)
class Context:
    model: LoadedModel
    revision: int | None
    history: History
    bundle_drivers: frozenset[str]
    names: Names

    @property
    def cutoff(self) -> RaceKey:
        cutoff = self.model.manifest.data_cutoff
        return (cutoff.season, cutoff.round)

    def cache_key(self, *arguments: object) -> tuple:
        return (self.model.tag, self.revision, *arguments)


@dataclass(frozen=True)
class DriverForecast:
    driver_id: str
    constructor_id: str
    p_win: float
    p_podium: float
    p_points: float
    p_dnf: float
    expected_position: float
    low_data: bool


@dataclass(frozen=True)
class Forecast:
    mode: str
    drivers: tuple[DriverForecast, ...]


@dataclass(frozen=True)
class TeammateForecast:
    constructor_id: str
    drivers: tuple[str, str]
    p_a_ahead: float
    quali_p_a_ahead: float
    wins: tuple[int, int]


@dataclass(frozen=True)
class Field:
    mode: str
    matrix: FeatureMatrix
    constructors: Mapping[str, str]
    scores: np.ndarray
    p_dnf: np.ndarray
    temperature: float


def seed_for(tag: str, season: int, round_number: int) -> int:
    digest = hashlib.sha256(f"{tag}:{season}:{round_number}".encode()).digest()
    return int.from_bytes(digest[:SEED_BYTES])


def feature_params(model: LoadedModel) -> FeatureParams:
    values = model.manifest.feature_params
    return FeatureParams(tuple(values["era_start_years"]), values["form_half_life_races"])


class Replay:
    def __init__(self, context: Context) -> None:
        self._history = context.history
        self._state = FeatureState(feature_params(context.model))
        self._latest: Sequence[Entry] = ()
        self._next = 0

    def before(self, key: RaceKey) -> tuple[FeatureState, dict[str, str]]:
        races = self._history.races
        while self._next < len(races) and races[self._next].key < key:
            race = races[self._next]
            entries = self._history.entries_for(race.key)
            self._state.add(race, entries, self._history.telemetry_for(race.key))
            self._latest = entries or self._latest
            self._next += 1
        return self._state, {entry.driver_id: entry.constructor_id for entry in self._latest}


def season_entries(context: Context, season: int, after_round: int) -> tuple[Entry, ...]:
    start = min(context.cutoff, (season, 0))
    return tuple(
        entry for entry in context.history.entries if start < entry.key <= (season, after_round)
    )


def dnf_probabilities(model: LoadedModel, matrix: np.ndarray) -> np.ndarray:
    booster = model.boosters["dnf"]
    columns = [FEATURE_NAMES[RACE_PRE].index(name) for name in booster.feature_name()]
    raw = booster.predict(matrix[:, columns], raw_score=True)
    calibration = model.manifest.calibration["dnf"]
    return np.exp(-np.logaddexp(0, -(calibration["a"] * raw + calibration["b"])))


def provisional_grid(entries: Sequence[Entry]) -> list[Entry]:
    if any(entry.session == records.RACE for entry in entries):
        return list(entries)
    grid = [
        replace(entry, session=records.RACE, grid=entry.position, position=None, q_best_ms=None)
        for entry in entries
        if entry.session == records.QUALIFYING and entry.position is not None
    ]
    return [*entries, *grid]


def race_field(context: Context, target: RaceInfo, mode: str | None = None) -> Field | None:
    state, latest = Replay(context).before(target.key)
    entries = context.history.entries_for(target.key)
    qualified = {
        entry.driver_id: entry.constructor_id
        for entry in entries
        if entry.session == records.QUALIFYING
    }
    if mode is None:
        mode = RACE_POST if qualified else RACE_PRE
        entries = provisional_grid(entries)
    telemetry = context.history.telemetry_for(target.key)
    matrix = state.matrix(target, entries, mode, telemetry)
    if not matrix.driver_ids:
        return None
    if mode == QUALI:
        p_dnf = np.zeros(len(matrix.driver_ids))
    else:
        reliability = (
            matrix if mode == RACE_PRE else state.matrix(target, entries, RACE_PRE, telemetry)
        )
        p_dnf = dnf_probabilities(context.model, reliability.X)
    return Field(
        mode,
        matrix,
        qualified or latest,
        context.model.boosters[mode].predict(matrix.X),
        p_dnf,
        context.model.manifest.calibration["temperature"][mode],
    )


class PredictionService:
    def __init__(self, store: ModelStore, simulations: int) -> None:
        self._store = store
        self._simulations = simulations
        self._lock = threading.Lock()
        self._context: Context | None = None
        self._bundle: tuple[str, History, Names] | None = None
        self.cache = LruCache()
        self.title_cache = LruCache()
        self._title_store = TitleStore(store.title_odds_dir)

    def context(self, db: Session) -> Context | None:
        model = self._store.current()
        if model is None:
            return None
        run = latest_sync(db)
        revision = run.id if run else None
        with self._lock:
            current = self._context
            if current and (current.model.tag, current.revision) == (model.tag, revision):
                return current
            try:
                self._context = self._build_context(db, model, revision)
            except Exception as error:
                logger.warning("model history not loaded: %s", type(error).__name__)
                return None
            return self._context

    def _build_context(self, db: Session, model: LoadedModel, revision: int | None) -> Context:
        if self._bundle is None or self._bundle[0] != model.tag:
            engine = create_engine(model.history_url)
            try:
                self._bundle = (model.tag, read_history(engine), read_names(engine))
            finally:
                engine.dispose()
        _, bundle, names = self._bundle
        cutoff = model.manifest.data_cutoff
        history = merge_with_app_history(db, bundle, (cutoff.season, cutoff.round))
        drivers = frozenset(entry.driver_id for entry in bundle.entries)
        return Context(model, revision, history, drivers, names)

    def _simulate(
        self, context: Context, target: RaceInfo, field: Field, places: int
    ) -> Simulation:
        rng = np.random.default_rng(seed_for(context.model.tag, *target.key))
        return simulate(
            field.scores, field.temperature, field.p_dnf, self._simulations, places, rng
        )

    def _forecast(self, context: Context, field: Field, result: Simulation) -> Forecast:
        drivers = [
            DriverForecast(
                driver_id=driver_id,
                constructor_id=field.constructors[driver_id],
                p_win=float(result.p_win[i]),
                p_podium=float(result.p_podium[i]),
                p_points=float(result.p_points[i]),
                p_dnf=float(result.p_dnf[i]),
                expected_position=float(result.expected_position[i]),
                low_data=field.matrix.low_data[i] or driver_id not in context.bundle_drivers,
            )
            for i, driver_id in enumerate(field.matrix.driver_ids)
        ]
        drivers.sort(key=lambda d: (d.expected_position, -d.p_win, d.driver_id))
        return Forecast(field.mode, tuple(drivers))

    def race(self, context: Context, target: RaceInfo) -> Forecast | None:
        field = race_field(context, target)
        if field is None:
            return None
        places = len(context.model.manifest.points["race"])
        result = self._simulate(context, target, field, places)
        return self._forecast(context, field, result)

    def qualifying(self, context: Context, target: RaceInfo) -> Forecast | None:
        field = race_field(context, target, QUALI)
        if field is None:
            return None
        result = self._simulate(context, target, field, QUALIFYING_CUT)
        return self._forecast(context, field, result)

    def teammates(self, context: Context, target: RaceInfo) -> list[TeammateForecast] | None:
        race = race_field(context, target)
        quali = race_field(context, target, QUALI)
        if race is None or quali is None:
            return None
        ranks = [self._ranks(context, target, field) for field in (race, quali)]
        columns = [
            {driver: i for i, driver in enumerate(field.matrix.driver_ids)}
            for field in (race, quali)
        ]
        teams: dict[str, list[str]] = {}
        for driver_id in race.matrix.driver_ids:
            if driver_id in columns[1]:
                teams.setdefault(race.constructors[driver_id], []).append(driver_id)
        duels = []
        for constructor_id, drivers in sorted(teams.items()):
            if len(drivers) < TEAMMATES:
                continue
            first, second = drivers[:TEAMMATES]
            chances = [
                float(np.mean(order[:, column[first]] < order[:, column[second]]))
                for order, column in zip(ranks, columns, strict=True)
            ]
            wins = season_head_to_head(context.history, target, first, second)
            duels.append(TeammateForecast(constructor_id, (first, second), *chances, wins))
        return duels

    def _ranks(self, context: Context, target: RaceInfo, field: Field) -> np.ndarray:
        rng = np.random.default_rng(seed_for(context.model.tag, *target.key))
        return draw_races(
            field.scores, field.temperature, field.p_dnf, self._simulations, rng
        ).ranks

    def championship(
        self,
        context: Context,
        season: int,
        after_round: int,
        current_points: Mapping[str, float],
        constructor_points: Mapping[str, float],
        remaining: Sequence[RaceInfo],
        replay: Replay | None = None,
    ) -> ChampionshipForecast:
        key = (
            context.model.tag,
            season,
            after_round,
            tuple(sorted(current_points.items())),
            tuple(sorted(constructor_points.items())),
            tuple(remaining),
        )

        def simulate_season() -> ChampionshipForecast:
            return self._simulate_season(
                replay or Replay(context),
                context,
                season,
                after_round,
                current_points,
                constructor_points,
                remaining,
            )

        def load_or_simulate() -> ChampionshipForecast:
            inputs = (key, self._simulations, season_entries(context, season, after_round))
            return self._title_store.get_or_compute(context.model.tag, inputs, simulate_season)

        return self.title_cache.get_or_compute((*key, context.revision), load_or_simulate)

    def _simulate_season(
        self,
        replay: Replay,
        context: Context,
        season: int,
        after_round: int,
        current_points: Mapping[str, float],
        constructor_points: Mapping[str, float],
        remaining: Sequence[RaceInfo],
    ) -> ChampionshipForecast:
        state, latest = replay.before((season, after_round + 1))
        teams = {
            entry.driver_id: entry.constructor_id
            for entry in context.history.entries
            if entry.season == season and entry.round <= after_round
        } | latest
        matrices = [state.matrix(race, (), RACE_PRE) for race in remaining]
        entrants = matrices[0].driver_ids if matrices else ()
        drivers = sorted(
            driver for driver in current_points.keys() | set(entrants) if driver in teams
        )
        columns = [drivers.index(driver) for driver in entrants]
        rounds = []
        for race, matrix in zip(remaining, matrices, strict=True):
            scores = np.zeros(len(drivers))
            p_dnf = np.ones(len(drivers))
            scores[columns] = context.model.boosters[RACE_PRE].predict(matrix.X)
            p_dnf[columns] = dnf_probabilities(context.model, matrix.X)
            rounds.append(RoundForecast(race.has_sprint, scores, p_dnf))
        points = context.model.manifest.points
        return simulate_championship(
            drivers,
            current_points,
            teams,
            rounds,
            PointsScheme(tuple(points["race"]), tuple(points["sprint"])),
            context.model.manifest.calibration["temperature"][RACE_PRE],
            self._simulations,
            np.random.default_rng(seed_for(context.model.tag, season, after_round)),
            constructor_points,
        )


def season_head_to_head(
    history: History, target: RaceInfo, first: str, second: str
) -> tuple[int, int]:
    wins = [0, 0]
    for race in history.races:
        if race.season != target.season or race.key >= target.key:
            continue
        results = {
            entry.driver_id: entry
            for entry in history.entries_for(race.key)
            if entry.session == records.RACE
        }
        own, other = results.get(first), results.get(second)
        if own is None or other is None or own.constructor_id != other.constructor_id:
            continue
        if duel := finish_duel(own, other):
            wins[duel < 0] += 1
    return (wins[0], wins[1])
