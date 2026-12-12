from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from predictor.model import records
from predictor.model.records import Entry
from predictor.model.simulate import PODIUM_SIZE
from predictor.predictions.race import METRIC_PRECISION

WIN = "win"
PODIUM = "podium"
POINTS = "points"
DNF = "dnf"
TARGETS = (WIN, PODIUM, POINTS, DNF)
BINS = 10
SLOPE_RANGE = (0.8, 1.2)
CLIP = 1e-6
CLASSIFIED = (records.FINISHED, records.LAPPED)


@dataclass(frozen=True)
class Observation:
    season: int
    target: str
    predicted: float
    baseline: float
    outcome: bool


def outcomes(entry: Entry, scoring_positions: int) -> dict[str, bool]:
    classified = entry.status_class in CLASSIFIED and entry.position is not None
    return {
        WIN: classified and entry.position == 1,
        PODIUM: classified and entry.position <= PODIUM_SIZE,
        POINTS: classified and entry.position <= scoring_positions,
        DNF: entry.status_class == records.DNF,
    }


class FrequencyBaseline:
    def __init__(self) -> None:
        self._starts: Counter[str] = Counter()
        self._hits: Counter[tuple[str, str]] = Counter()
        self._all_starts = 0
        self._all_hits: Counter[str] = Counter()

    def add(self, entry: Entry, scoring_positions: int) -> None:
        self._starts[entry.driver_id] += 1
        self._all_starts += 1
        for target, hit in outcomes(entry, scoring_positions).items():
            self._hits[(entry.driver_id, target)] += hit
            self._all_hits[target] += hit

    def rate(self, driver_id: str, target: str) -> float:
        if self._starts[driver_id]:
            return self._hits[(driver_id, target)] / self._starts[driver_id]
        return self._all_hits[target] / self._all_starts if self._all_starts else 0.0


def brier(predicted: np.ndarray, outcome: np.ndarray) -> float:
    return float(np.mean((predicted - outcome) ** 2))


def log_loss(predicted: np.ndarray, outcome: np.ndarray) -> float:
    p = np.clip(predicted, CLIP, 1 - CLIP)
    return float(-np.mean(np.where(outcome, np.log(p), np.log1p(-p))))


def reliability(predicted: np.ndarray, outcome: np.ndarray) -> list[dict]:
    index = np.minimum((predicted * BINS).astype(int), BINS - 1)
    table = []
    for number in range(BINS):
        inside = index == number
        count = int(inside.sum())
        table.append(
            {
                "from": number / BINS,
                "to": (number + 1) / BINS,
                "count": count,
                "predicted": float(predicted[inside].mean()) if count else None,
                "observed": float(outcome[inside].mean()) if count else None,
            }
        )
    return table


def reliability_slope(table: Sequence[dict]) -> float | None:
    filled = [row for row in table if row["count"]]
    if len(filled) < 2:
        return None
    weights = np.array([row["count"] for row in filled], dtype=float)
    x = np.array([row["predicted"] for row in filled])
    y = np.array([row["observed"] for row in filled])
    centred = x - np.average(x, weights=weights)
    spread = float(weights @ centred**2)
    if not spread:
        return None
    return float(weights @ (centred * (y - np.average(y, weights=weights))) / spread)


def scores(observations: Sequence[Observation]) -> dict:
    outcome = np.array([o.outcome for o in observations], dtype=float)
    columns = {
        "model": np.array([o.predicted for o in observations]),
        "frequency": np.array([o.baseline for o in observations]),
    }
    return {
        name: {
            "brier": round(brier(values, outcome), METRIC_PRECISION + 1),
            "log_loss": round(log_loss(values, outcome), METRIC_PRECISION + 1),
        }
        for name, values in columns.items()
    }


def summarise_probabilities(observations: Sequence[Observation]) -> dict:
    summary = {}
    for target in TARGETS:
        chosen = [o for o in observations if o.target == target]
        if not chosen:
            continue
        table = reliability(
            np.array([o.predicted for o in chosen]),
            np.array([o.outcome for o in chosen], dtype=float),
        )
        slope = reliability_slope(table)
        low, high = SLOPE_RANGE
        summary[target] = {
            "overall": scores(chosen),
            "seasons": {
                str(season): scores([o for o in chosen if o.season == season])
                for season in sorted({o.season for o in chosen})
            },
            "reliability": table,
            "slope": None if slope is None else round(slope, METRIC_PRECISION),
            "miscalibrated": slope is not None and not low <= slope <= high,
        }
    return summary
