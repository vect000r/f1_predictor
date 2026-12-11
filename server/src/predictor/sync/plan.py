from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from predictor.domain import RESULT_SESSION_KINDS, SessionKind
from predictor.model.telemetry import PRACTICE_SESSIONS
from predictor.sync.policy import SyncPolicy

STANDINGS_KINDS = (SessionKind.SPRINT, SessionKind.RACE)
TELEMETRY_KINDS = (SessionKind.SPRINT_QUALIFYING, SessionKind.QUALIFYING, SessionKind.RACE)


class TaskKind(StrEnum):
    SCHEDULE_CURRENT = "schedule_current"
    SCHEDULE_SEASON = "schedule_season"
    SEASON_FULL = "season_full"
    SESSION_RESULTS = "session_results"
    STANDINGS = "standings"
    ROUND_CORRECTIONS = "round_corrections"
    TELEMETRY = "telemetry"
    MODEL_REFRESH = "model_refresh"


@dataclass(frozen=True)
class SessionView:
    kind: SessionKind
    starts_at: datetime | None
    has_results: bool


@dataclass(frozen=True)
class RaceView:
    season: int
    round: int
    cancelled: bool
    sessions: tuple[SessionView, ...]
    telemetry: frozenset[str] = frozenset()

    @property
    def completed(self) -> bool:
        return any(s.kind == SessionKind.RACE and s.has_results for s in self.sessions)


@dataclass(frozen=True)
class TaskState:
    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None


@dataclass(frozen=True)
class SyncTask:
    key: str
    kind: TaskKind
    season: int | None = None
    round: int | None = None
    session_kind: SessionKind | None = None
    session_type: str | None = None


KEY_TEMPLATES = {
    TaskKind.SCHEDULE_CURRENT: "schedule:current",
    TaskKind.SCHEDULE_SEASON: "schedule:{season}",
    TaskKind.SEASON_FULL: "full:{season}",
    TaskKind.SESSION_RESULTS: "session:{season}:{round}:{session_kind}",
    TaskKind.STANDINGS: "standings:{season}:{round}",
    TaskKind.ROUND_CORRECTIONS: "corrections:{season}:{round}",
    TaskKind.TELEMETRY: "telemetry:{season}:{round}:{session_type}",
    TaskKind.MODEL_REFRESH: "model:refresh",
}
COVERED_BY_FULL = (TaskKind.SESSION_RESULTS, TaskKind.STANDINGS, TaskKind.ROUND_CORRECTIONS)
DEFAULT_POLICY = SyncPolicy()


def make_task(kind, season=None, round=None, session_kind=None, session_type=None) -> SyncTask:
    key = KEY_TEMPLATES[kind].format(
        season=season, round=round, session_kind=session_kind, session_type=session_type
    )
    return SyncTask(key, kind, season, round, session_kind, session_type)


CURRENT_SCHEDULE = make_task(TaskKind.SCHEDULE_CURRENT)


def full_tasks(seasons: Iterable[int]) -> list[SyncTask]:
    return [CURRENT_SCHEDULE, *(make_task(TaskKind.SEASON_FULL, year) for year in seasons)]


def plan_tasks(
    now: datetime,
    races: Sequence[RaceView],
    states: Mapping[str, TaskState],
    min_season: int,
    durations: Mapping[SessionKind, timedelta],
    policy: SyncPolicy = DEFAULT_POLICY,
) -> list[SyncTask]:
    if now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    tasks = [
        *_schedule_tasks(now, races, states, min_season, policy),
        *_session_tasks(now, races, states, durations, policy),
        *_correction_tasks(now, races, states, durations, policy),
        *_telemetry_tasks(now, races, states, durations, policy),
        *_full_resync_tasks(now, races, states, policy),
        *_model_tasks(now, states, policy),
    ]
    return _finalize(tasks)


def _state(states: Mapping[str, TaskState], task: SyncTask) -> TaskState:
    return states.get(task.key, TaskState())


def _is_stale(state: TaskState, now: datetime, interval: timedelta) -> bool:
    return state.last_success_at is None or now - state.last_success_at >= interval


def _schedule_tasks(now, races, states, min_season, policy) -> list[SyncTask]:
    seasons = {race.season for race in races}
    latest = max(seasons, default=None)
    in_season = any(not r.cancelled and not r.completed for r in races if r.season == latest)
    interval = (
        policy.in_season_schedule_refresh if in_season else policy.off_season_schedule_refresh
    )
    tasks = [CURRENT_SCHEDULE] if _is_stale(_state(states, CURRENT_SCHEDULE), now, interval) else []
    if latest is None:
        return tasks
    gaps = [year for year in range(min_season, latest + 1) if year not in seasons]
    tasks += [make_task(TaskKind.SCHEDULE_SEASON, year) for year in gaps]
    fulls = [
        make_task(TaskKind.SEASON_FULL, year) for year in sorted(seasons) if year >= min_season
    ]
    return tasks + [task for task in fulls if _state(states, task).last_success_at is None]


def _session_tasks(now, races, states, durations, policy) -> list[SyncTask]:
    tasks = []
    for race in races:
        for session in race.sessions:
            is_plannable = not race.cancelled and session.starts_at is not None
            if is_plannable and session.kind in RESULT_SESSION_KINDS:
                tasks += _due_for_session(now, race, session, states, durations, policy)
    return tasks


def _due_for_session(now, race, session, states, durations, policy) -> list[SyncTask]:
    end = session.starts_at + durations[session.kind]
    if not end + min(policy.checkpoint_offsets) <= now <= end + policy.session_window:
        return []
    checkpoints = _checkpoints(end, policy)
    results = make_task(TaskKind.SESSION_RESULTS, race.season, race.round, session.kind)
    results_state = _state(states, results)
    standings = make_task(TaskKind.STANDINGS, race.season, race.round)
    tasks = []
    if _checkpoint_due(results_state, checkpoints, now) or _missing_retry_due(
        results_state, session.has_results, now, policy
    ):
        tasks.append(results)
    if session.kind in STANDINGS_KINDS and _checkpoint_due(
        _state(states, standings), checkpoints, now
    ):
        tasks.append(standings)
    return tasks


def _checkpoints(end: datetime, policy: SyncPolicy) -> list[datetime]:
    offsets = [end + offset for offset in policy.checkpoint_offsets]
    return [*offsets, _next_morning(end, policy.next_day_hour_utc)]


def _next_morning(end: datetime, hour: int) -> datetime:
    end_utc = end.astimezone(UTC)
    morning = end_utc.replace(hour=hour, minute=0, second=0, microsecond=0)
    return morning if morning > end_utc else morning + timedelta(days=1)


def _checkpoint_due(state: TaskState, checkpoints: Sequence[datetime], now: datetime) -> bool:
    attempt = state.last_attempt_at
    return any(c <= now and (attempt is None or attempt < c) for c in checkpoints)


def _missing_retry_due(state, has_data, now, policy) -> bool:
    attempt = state.last_attempt_at
    return not has_data and attempt is not None and now - attempt >= policy.missing_retry_interval


def _telemetry_ends(race, durations, policy) -> Iterator[tuple[str, datetime]]:
    starts = {s.kind: s.starts_at for s in race.sessions if s.starts_at}
    for kind in TELEMETRY_KINDS:
        if kind in starts:
            duration = durations.get(kind, durations[SessionKind.QUALIFYING])
            yield kind.value, starts[kind] + duration
    if sprint_anchor := starts.get(SessionKind.SPRINT_QUALIFYING):
        yield PRACTICE_SESSIONS[0], sprint_anchor - policy.sprint_practice_lead
    elif anchor := starts.get(SessionKind.QUALIFYING):
        for session_type, lead in zip(PRACTICE_SESSIONS, policy.practice_leads, strict=True):
            yield session_type, anchor - lead


def _telemetry_tasks(now, races, states, durations, policy) -> list[SyncTask]:
    tasks = []
    for race in (race for race in races if not race.cancelled):
        for session_type, end in _telemetry_ends(race, durations, policy):
            if not end + min(policy.checkpoint_offsets) <= now <= end + policy.session_window:
                continue
            task = make_task(TaskKind.TELEMETRY, race.season, race.round, session_type=session_type)
            state = _state(states, task)
            if _checkpoint_due(state, _checkpoints(end, policy), now) or _missing_retry_due(
                state, session_type in race.telemetry, now, policy
            ):
                tasks.append(task)
    return tasks


def _race_end(race: RaceView, durations: Mapping[SessionKind, timedelta]) -> datetime | None:
    starts = [s.starts_at for s in race.sessions if s.kind == SessionKind.RACE and s.starts_at]
    return starts[0] + durations[SessionKind.RACE] if starts else None


def _correction_tasks(now, races, states, durations, policy) -> list[SyncTask]:
    earliest = now - timedelta(days=policy.correction_days)
    recent = []
    for race in races:
        end = _race_end(race, durations)
        if race.completed and not race.cancelled and end is not None and earliest <= end <= now:
            recent.append((end, race))
    recent.sort(key=lambda item: item[0], reverse=True)
    latest = recent[: policy.correction_rounds]
    candidates = [make_task(TaskKind.ROUND_CORRECTIONS, r.season, r.round) for _, r in latest]
    return [t for t in candidates if _is_stale(_state(states, t), now, policy.correction_interval)]


def _full_resync_tasks(now, races, states, policy) -> list[SyncTask]:
    completed_seasons = {race.season for race in races if race.completed}
    if not completed_seasons:
        return []
    task = make_task(TaskKind.SEASON_FULL, max(completed_seasons))
    last_success = _state(states, task).last_success_at
    due = last_success is not None and now - last_success >= policy.full_resync_interval
    return [task] if due else []


def _model_tasks(now, states, policy) -> list[SyncTask]:
    interval = policy.model_refresh_interval
    if interval is None:
        return []
    task = make_task(TaskKind.MODEL_REFRESH)
    return [task] if _is_stale(_state(states, task), now, interval) else []


def _finalize(tasks: list[SyncTask]) -> list[SyncTask]:
    fully_synced = {task.season for task in tasks if task.kind == TaskKind.SEASON_FULL}
    kept = {
        task.key: task
        for task in tasks
        if task.kind not in COVERED_BY_FULL or task.season not in fully_synced
    }
    kind_order = list(TaskKind)
    return sorted(
        kept.values(),
        key=lambda t: (kind_order.index(t.kind), t.season or 0, t.round or 0, t.key),
    )
