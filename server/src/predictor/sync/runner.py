import logging
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from predictor.db.models import (
    PracticeAggregate,
    Race,
    Season,
    SessionResult,
    SessionWeatherSummary,
    SyncRun,
    SyncTaskState,
)
from predictor.domain import SessionKind
from predictor.settings import Settings
from predictor.sources.jolpica import JolpicaClient
from predictor.sources.openf1 import OpenF1Client
from predictor.sync.executors import EXECUTORS, ExecutionContext, Executor
from predictor.sync.plan import RaceView, SessionView, SyncTask, TaskKind, TaskState, plan_tasks
from predictor.sync.policy import SyncPolicy

logger = logging.getLogger(__name__)

SUMMARY_LIMIT = 500
RUNNING = "running"
OK = "ok"
FAILED = "failed"
MAX_PLANNING_PASSES = 3


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class CycleReport:
    tasks_run: int = 0
    tasks_failed: int = 0
    changed: int = 0
    failed_keys: tuple[str, ...] = ()


class SyncRunNotFoundError(LookupError):
    pass


def durations_from_settings(settings: Settings) -> dict[SessionKind, timedelta]:
    return {
        SessionKind.QUALIFYING: timedelta(minutes=settings.qualifying_duration_minutes),
        SessionKind.SPRINT: timedelta(minutes=settings.sprint_duration_minutes),
        SessionKind.RACE: timedelta(minutes=settings.race_duration_minutes),
    }


def stored_telemetry(session: Session) -> dict[int, set[str]]:
    found: defaultdict[int, set[str]] = defaultdict(set)
    for model in (PracticeAggregate, SessionWeatherSummary):
        for race_id, session_type in session.execute(
            select(model.race_id, model.session_type).distinct()
        ):
            found[race_id].add(session_type)
    return found


def load_race_views(session: Session, min_season: int) -> list[RaceView]:
    with_results = set(session.scalars(select(SessionResult.session_id).distinct()))
    telemetry = stored_telemetry(session)
    races = session.scalars(
        select(Race)
        .where(Race.season >= min_season)
        .options(selectinload(Race.sessions))
        .order_by(Race.season, Race.round)
    )
    return [
        RaceView(
            race.season,
            race.round,
            race.cancelled,
            tuple(
                SessionView(item.kind, item.starts_at, item.id in with_results)
                for item in race.sessions
            ),
            frozenset(telemetry.get(race.id, ())),
        )
        for race in races
    ]


def load_task_states(session: Session) -> dict[str, TaskState]:
    return {
        state.key: TaskState(state.last_attempt_at, state.last_success_at)
        for state in session.scalars(select(SyncTaskState))
    }


def merge_reports(first: CycleReport, second: CycleReport) -> CycleReport:
    return CycleReport(
        tasks_run=first.tasks_run + second.tasks_run,
        tasks_failed=first.tasks_failed + second.tasks_failed,
        changed=first.changed + second.changed,
        failed_keys=(*first.failed_keys, *second.failed_keys),
    )


def record_attempt(session: Session, key: str, now: datetime, succeeded: bool) -> None:
    state = session.get(SyncTaskState, key)
    if state is None:
        state = SyncTaskState(key=key, consecutive_failures=0)
        session.add(state)
    state.last_attempt_at = now
    if succeeded:
        state.last_success_at = now
        state.last_status = OK
        state.consecutive_failures = 0
    else:
        state.last_status = FAILED
        state.consecutive_failures += 1


def failure_summary(failed_keys: Sequence[str]) -> str:
    summary = f"{len(failed_keys)} task(s) failed: {', '.join(failed_keys)}"
    return summary[:SUMMARY_LIMIT]


class SyncRunner:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        jolpica: JolpicaClient,
        openf1: OpenF1Client,
        settings: Settings,
        clock: Callable[[], datetime] = utc_now,
        policy: SyncPolicy | None = None,
        executors: Mapping[TaskKind, Executor] = EXECUTORS,
    ) -> None:
        self._session_factory = session_factory
        self._jolpica = jolpica
        self._openf1 = openf1
        self._settings = settings
        self._clock = clock
        self._policy = policy or SyncPolicy()
        self._executors = executors

    def start_run(self) -> int:
        with self._session_factory() as session:
            run = SyncRun(started_at=self._clock(), status=RUNNING)
            session.add(run)
            session.commit()
            return run.id

    def finish_run(self, run_id: int, report: CycleReport) -> None:
        with self._session_factory() as session:
            run = session.get(SyncRun, run_id)
            if run is None:
                raise SyncRunNotFoundError(f"sync run {run_id} not found")
            run.finished_at = self._clock()
            run.tasks_run = report.tasks_run
            run.tasks_failed = report.tasks_failed
            run.status = FAILED if report.tasks_failed else OK
            run.error_summary = failure_summary(report.failed_keys) if report.tasks_failed else None
            session.commit()

    def stored_seasons(self) -> list[int]:
        with self._session_factory() as session:
            years = session.scalars(
                select(Season.year)
                .where(Season.year >= self._settings.min_season)
                .order_by(Season.year)
            )
            return list(years)

    def run_cycle(self) -> CycleReport:
        run_id = self.start_run()
        report = CycleReport()
        planned_keys: set[str] = set()
        for _ in range(MAX_PLANNING_PASSES):
            tasks = [task for task in self._plan() if task.key not in planned_keys]
            if not tasks:
                break
            planned_keys.update(task.key for task in tasks)
            report = merge_reports(report, self.run_tasks(tasks))
        self.finish_run(run_id, report)
        return report

    def _plan(self) -> list[SyncTask]:
        with self._session_factory() as session:
            races = load_race_views(session, self._settings.min_season)
            states = load_task_states(session)
        return plan_tasks(
            self._clock(),
            races,
            states,
            self._settings.min_season,
            durations_from_settings(self._settings),
            self._policy,
        )

    def run_tasks(self, tasks: Sequence[SyncTask]) -> CycleReport:
        report = CycleReport()
        for task in tasks:
            report = self._add(report, task, *self._run_one(task))
        return report

    @staticmethod
    def _add(report: CycleReport, task: SyncTask, changed: int, failed: bool) -> CycleReport:
        return CycleReport(
            tasks_run=report.tasks_run + 1,
            tasks_failed=report.tasks_failed + failed,
            changed=report.changed + changed,
            failed_keys=(*report.failed_keys, task.key) if failed else report.failed_keys,
        )

    def _run_one(self, task: SyncTask) -> tuple[int, bool]:
        now = self._clock()
        try:
            with self._session_factory() as session:
                context = ExecutionContext(
                    session, self._jolpica, self._openf1, self._settings, now
                )
                result = self._executors[task.kind](context, task)
                record_attempt(session, task.key, now, succeeded=True)
                session.commit()
        except Exception as error:
            logger.warning("task %s failed: %s", task.key, type(error).__name__)
            logger.debug("task %s traceback", task.key, exc_info=True)
            with self._session_factory() as session:
                record_attempt(session, task.key, now, succeeded=False)
                session.commit()
            return 0, True
        return result.changed, False
