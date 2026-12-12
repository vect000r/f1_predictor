from collections import Counter, defaultdict
from dataclasses import dataclass

from predictor.model import records
from predictor.model.records import History

CLASSIFIED = (records.FINISHED, records.LAPPED)


@dataclass(frozen=True)
class PointsScheme:
    race: tuple[float, ...]
    sprint: tuple[float, ...]


def session_points(history: History, session: str) -> tuple[float, ...]:
    scored = [
        entry
        for entry in history.entries
        if entry.session == session
        and entry.status_class in CLASSIFIED
        and entry.position is not None
        and entry.points is not None
    ]
    if not scored:
        return ()
    latest = max(entry.season for entry in scored)
    seen: defaultdict[int, Counter[float]] = defaultdict(Counter)
    for entry in scored:
        if entry.season == latest:
            seen[entry.position][entry.points] += 1
    table = []
    for position in range(1, max(seen) + 1):
        counts = seen.get(position, Counter({0.0: 1}))
        table.append(min(counts, key=lambda points: (-counts[points], points)))
    while table and not table[-1]:
        table.pop()
    return tuple(table)


def derive_points(history: History) -> PointsScheme:
    return PointsScheme(
        session_points(history, records.RACE), session_points(history, records.SPRINT)
    )
