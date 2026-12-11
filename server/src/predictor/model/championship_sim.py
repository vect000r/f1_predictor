from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from predictor.model.points import PointsScheme
from predictor.model.simulate import draw_races

TOP_PLACES = 3
LOW_PERCENTILE = 10
HIGH_PERCENTILE = 90


@dataclass(frozen=True)
class RoundForecast:
    has_sprint: bool
    scores: np.ndarray
    p_dnf: np.ndarray


@dataclass(frozen=True)
class Outlook:
    p_title: float
    p_top3: float
    expected_points: float
    points_p10: float
    points_p90: float


@dataclass(frozen=True)
class ChampionshipForecast:
    drivers: dict[str, Outlook]
    constructors: dict[str, Outlook]


def points_by_rank(table: Sequence[float], field_size: int) -> np.ndarray:
    awarded = np.zeros(field_size)
    scoring = min(len(table), field_size)
    awarded[:scoring] = table[:scoring]
    return awarded


def outlooks(
    names: Sequence[str], totals: np.ndarray, wins: np.ndarray, rng: np.random.Generator
) -> dict[str, Outlook]:
    order = np.lexsort((rng.random(totals.shape), wins, totals), axis=-1)[:, ::-1]
    champion = np.bincount(order[:, 0], minlength=len(names)) / len(totals)
    top = np.bincount(order[:, :TOP_PLACES].ravel(), minlength=len(names)) / len(totals)
    low, high = np.percentile(totals, [LOW_PERCENTILE, HIGH_PERCENTILE], axis=0)
    expected = totals.mean(axis=0)
    return {
        name: Outlook(
            p_title=float(champion[i]),
            p_top3=float(top[i]),
            expected_points=float(expected[i]),
            points_p10=float(low[i]),
            points_p90=float(high[i]),
        )
        for i, name in enumerate(names)
    }


def simulate_championship(
    driver_ids: Sequence[str],
    current_points: Mapping[str, float],
    constructors: Mapping[str, str],
    rounds: Sequence[RoundForecast],
    scheme: PointsScheme,
    temperature: float,
    n_sims: int,
    rng: np.random.Generator,
    constructor_points: Mapping[str, float] | None = None,
) -> ChampionshipForecast:
    if not driver_ids:
        return ChampionshipForecast({}, {})
    teams = sorted({constructors[driver] for driver in driver_ids})
    membership = np.array(
        [[constructors[driver] == team for team in teams] for driver in driver_ids], dtype=float
    )
    start = np.array([current_points.get(driver, 0.0) for driver in driver_ids])
    gained = np.zeros((n_sims, len(driver_ids)))
    wins = np.zeros((n_sims, len(driver_ids)))
    for forecast in rounds:
        tables = [scheme.race, *([scheme.sprint] if forecast.has_sprint else [])]
        for session, table in enumerate(tables):
            draws = draw_races(forecast.scores, temperature, forecast.p_dnf, n_sims, rng)
            awarded = points_by_rank(table, len(driver_ids))[draws.ranks]
            gained += np.where(draws.retired, 0.0, awarded)
            if session == 0:
                wins += (draws.ranks == 0) & ~draws.retired
    team_start = (
        start @ membership
        if constructor_points is None
        else np.array([constructor_points.get(team, 0.0) for team in teams])
    )
    return ChampionshipForecast(
        drivers=outlooks(driver_ids, start + gained, wins, rng),
        constructors=outlooks(teams, team_start + gained @ membership, wins @ membership, rng),
    )
