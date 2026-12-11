from dataclasses import dataclass

import numpy as np

PODIUM_SIZE = 3


@dataclass(frozen=True)
class Draws:
    ranks: np.ndarray
    retired: np.ndarray


@dataclass(frozen=True)
class Simulation:
    p_win: np.ndarray
    p_podium: np.ndarray
    p_points: np.ndarray
    p_dnf: np.ndarray
    expected_position: np.ndarray
    position_matrix: np.ndarray


def draw_races(
    scores: np.ndarray,
    temperature: float,
    p_dnf: np.ndarray,
    n_sims: int,
    rng: np.random.Generator,
) -> Draws:
    if temperature <= 0 or n_sims < 1:
        raise ValueError("temperature and n_sims must be positive")
    shape = (n_sims, len(scores))
    retired = rng.random(shape) < p_dnf
    perturbed = np.asarray(scores, dtype=np.float64) / temperature + rng.gumbel(size=shape)
    if perturbed.size:
        spread = np.ptp(perturbed) + 1
        perturbed = np.where(retired, perturbed - spread, perturbed)
    order = np.argsort(-perturbed, axis=1)
    ranks = np.empty(shape, dtype=np.int64)
    np.put_along_axis(ranks, order, np.arange(shape[1])[None, :], axis=1)
    return Draws(ranks, retired)


def simulate(
    scores: np.ndarray,
    temperature: float,
    p_dnf: np.ndarray,
    n_sims: int,
    scoring_positions: int,
    rng: np.random.Generator,
) -> Simulation:
    draws = draw_races(scores, temperature, p_dnf, n_sims, rng)
    n = len(scores)
    cells = np.arange(n) * n + draws.ranks
    counts = np.bincount(cells.ravel(), minlength=n * n).reshape(n, n)
    matrix = counts / n_sims
    return Simulation(
        p_win=counts[:, :1].sum(axis=1) / n_sims,
        p_podium=counts[:, :PODIUM_SIZE].sum(axis=1) / n_sims,
        p_points=counts[:, :scoring_positions].sum(axis=1) / n_sims,
        p_dnf=draws.retired.mean(axis=0),
        expected_position=matrix @ np.arange(1, n + 1),
        position_matrix=matrix,
    )
