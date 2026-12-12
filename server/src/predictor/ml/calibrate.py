import math
from collections.abc import Sequence

import numpy as np
from scipy.optimize import minimize, minimize_scalar

from predictor.ml import params
from predictor.ml.pl_baseline import log_likelihood

LOG_TEMPERATURE_BOUNDS = (math.log(0.01), math.log(100))


def top_log_likelihood(scores: np.ndarray, depth: int) -> float:
    rest = log_likelihood(scores[depth:])[0] if len(scores) > depth else 0.0
    return log_likelihood(scores)[0] - rest


def fit_temperature(races: Sequence[np.ndarray], depth: int = params.TEMPERATURE_DEPTH) -> float:
    usable = [np.asarray(scores, dtype=np.float64) for scores in races if len(scores) >= 2]
    if not usable:
        raise ValueError("temperature needs at least one finishing order")

    def loss(log_temperature: float) -> float:
        temperature = math.exp(log_temperature)
        return -sum(top_log_likelihood(scores / temperature, depth) for scores in usable)

    best = minimize_scalar(loss, bounds=LOG_TEMPERATURE_BOUNDS, method="bounded")
    return float(math.exp(best.x))


def platt(raw: np.ndarray, a: float, b: float) -> np.ndarray:
    return np.exp(-np.logaddexp(0, -(a * np.asarray(raw, dtype=np.float64) + b)))


def fit_platt(raw: np.ndarray, outcomes: np.ndarray) -> tuple[float, float]:
    x = np.asarray(raw, dtype=np.float64)
    positives = float(np.sum(outcomes))
    negatives = len(x) - positives
    if not len(x):
        raise ValueError("Platt scaling needs examples")
    targets = np.where(outcomes, (positives + 1) / (positives + 2), 1 / (negatives + 2))

    def loss(theta: np.ndarray) -> tuple[float, np.ndarray]:
        z = theta[0] * x + theta[1]
        error = platt(x, *theta) - targets
        total = np.sum(np.logaddexp(0, z) - targets * z)
        return float(total), np.array([error @ x, error.sum()])

    prior = math.log((positives + 1) / (negatives + 1))
    a, b = minimize(loss, np.array([0.0, prior]), jac=True, method="BFGS").x
    return float(a), float(b)
