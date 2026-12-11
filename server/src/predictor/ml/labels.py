from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from predictor.ml import params
from predictor.model import records
from predictor.model.features import QUALI, FeatureParams, build_all
from predictor.model.records import Entry, History, RaceInfo

CLASSIFIED = (records.FINISHED, records.LAPPED)


@dataclass(frozen=True)
class Group:
    race: RaceInfo
    driver_ids: tuple[str, ...]
    constructor_ids: tuple[str, ...]
    X: np.ndarray
    labelled: np.ndarray
    labels: np.ndarray
    positions: dict[str, int]
    qualifying: dict[str, int]
    race_order: tuple[tuple[str, str], ...]

    @property
    def key(self) -> tuple[int, int]:
        return self.race.key

    @property
    def season(self) -> int:
        return self.race.season


def relevance(entry: Entry) -> int:
    if entry.position is None or entry.status_class not in CLASSIFIED:
        return 0
    return max(0, params.LABEL_DEPTH + 1 - entry.position)


def positions_of(entries: list[Entry]) -> dict[str, int]:
    return {entry.driver_id: entry.position for entry in entries if entry.position is not None}


def build_groups(history: History, mode: str, feature_params: FeatureParams) -> Iterator[Group]:
    target_session = records.QUALIFYING if mode == QUALI else records.RACE
    latest_team: dict[str, str] = {}
    for race, matrix in build_all(history, mode, feature_params):
        entries = history.entries_for(race.key)
        sessions = {
            session: [entry for entry in entries if entry.session == session]
            for session in (records.QUALIFYING, records.RACE)
        }
        actual = {entry.driver_id: entry for entry in sessions[target_session]}
        labelled = np.array([driver in actual for driver in matrix.driver_ids], dtype=bool)
        if labelled.sum() >= 2:
            announced = {e.driver_id: e.constructor_id for e in sessions[records.QUALIFYING]}
            teams = latest_team | announced
            finishers = sorted(
                (e for e in sessions[records.RACE] if e.position is not None),
                key=lambda e: e.position,
            )
            yield Group(
                race=race,
                driver_ids=matrix.driver_ids,
                constructor_ids=tuple(teams[driver] for driver in matrix.driver_ids),
                X=matrix.X,
                labelled=labelled,
                labels=np.array(
                    [relevance(actual[d]) for d in matrix.driver_ids if d in actual], dtype=int
                ),
                positions=positions_of(sessions[target_session]),
                qualifying=positions_of(sessions[records.QUALIFYING]),
                race_order=tuple((e.driver_id, e.constructor_id) for e in finishers),
            )
        latest_team |= {entry.driver_id: entry.constructor_id for entry in entries}
