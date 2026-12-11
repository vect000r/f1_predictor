from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize

from predictor.ml import params

Entrant = tuple[str, str]


@dataclass(frozen=True)
class PlackettLuce:
    drivers: dict[str, float]
    constructors: dict[str, float]

    def strength(self, entrant: Entrant) -> float:
        driver, constructor = entrant
        return self.drivers.get(driver, 0.0) + self.constructors.get(constructor, 0.0)

    def order(self, entrants: Sequence[Entrant]) -> tuple[str, ...]:
        ranked = sorted(entrants, key=lambda entrant: (-self.strength(entrant), entrant[0]))
        return tuple(driver for driver, _ in ranked)


def log_likelihood(strengths: np.ndarray) -> tuple[float, np.ndarray]:
    remaining = np.logaddexp.accumulate(strengths[::-1])[::-1]
    gradient = 1 - np.exp(strengths + np.logaddexp.accumulate(-remaining))
    return float(np.sum(strengths - remaining)), gradient


def fit_plackett_luce(
    races: Sequence[tuple[int, Sequence[Entrant]]],
    season: int,
    half_life: float = params.PL_HALF_LIFE_SEASONS,
    penalty: float = params.PL_L2,
) -> PlackettLuce:
    drivers = sorted({driver for _, order in races for driver, _ in order})
    constructors = sorted({team for _, order in races for _, team in order})
    driver_index = {name: index for index, name in enumerate(drivers)}
    team_index = {name: len(drivers) + index for index, name in enumerate(constructors)}
    encoded = [
        (
            0.5 ** ((season - race_season) / half_life),
            np.array([driver_index[driver] for driver, _ in order]),
            np.array([team_index[team] for _, team in order]),
        )
        for race_season, order in races
        if len(order) >= 2
    ]

    def loss(theta: np.ndarray) -> tuple[float, np.ndarray]:
        total = penalty * float(theta @ theta) / 2
        gradient = penalty * theta
        for weight, driver_ids, team_ids in encoded:
            value, slope = log_likelihood(theta[driver_ids] + theta[team_ids])
            total -= weight * value
            np.add.at(gradient, driver_ids, -weight * slope)
            np.add.at(gradient, team_ids, -weight * slope)
        return total, gradient

    size = len(drivers) + len(constructors)
    theta = minimize(loss, np.zeros(size), jac=True, method="L-BFGS-B").x if size else []
    return PlackettLuce(
        {name: float(theta[index]) for name, index in driver_index.items()},
        {name: float(theta[index]) for name, index in team_index.items()},
    )
