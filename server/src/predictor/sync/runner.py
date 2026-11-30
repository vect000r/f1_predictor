import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session, sessionmaker

from predictor.db.models import SyncRun, SyncTaskState
from predictor.settings import Settings
from predictor.sources.jolpica import JolpicaClient
from predictor.sources.openf1 import OpenF1Client
from predictor.sync.executors import EXECUTORS, ExecutionContext, Executor
from predictor.sync.plan import SyncTask, TaskKind
from predictor.sync.policy import SyncPolicy

logger = logging.getLogger(__name__)

SUMMARY_LIMIT = 500
RUNNING = "running"
OK = "ok"
FAILED = "failed"


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class CycleReport:
    tasks_run: int = 0
    tasks_failed: int = 0
    changed: int = 0
    failed_keys: tuple[str, ...] = ()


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
            run.finished_at = self._clock()
            run.tasks_run = report.tasks_run
            run.tasks_failed = report.tasks_failed
            run.status = FAILED if report.tasks_failed else OK
            run.error_summary = failure_summary(report.failed_keys) if report.tasks_failed else None
            session.commit()

    def run_tasks(self, tasks: Sequence[SyncTask]) -> CycleReport:
        report = CycleReport()
        for task in tasks:
            executor = self._executors.get(task.kind)
            if executor is None:
                logger.info("skipping task %s: no executor for %s", task.key, task.kind)
                continue
            report = self._add(report, task, *self._run_one(executor, task))
        return report

    @staticmethod
    def _add(report: CycleReport, task: SyncTask, changed: int, failed: bool) -> CycleReport:
        return CycleReport(
            tasks_run=report.tasks_run + 1,
            tasks_failed=report.tasks_failed + failed,
            changed=report.changed + changed,
            failed_keys=(*report.failed_keys, task.key) if failed else report.failed_keys,
        )

    def _run_one(self, executor: Executor, task: SyncTask) -> tuple[int, bool]:
        now = self._clock()
        try:
            with self._session_factory() as session:
                context = ExecutionContext(
                    session, self._jolpica, self._openf1, self._settings, now
                )
                result = executor(context, task)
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
