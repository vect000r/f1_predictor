import logging
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from predictor.db.engine import make_session_factory
from predictor.db.models import Base, Season, SyncRun, SyncTaskState
from predictor.ingest.common import IngestResult
from predictor.settings import Settings
from predictor.sync.plan import TaskKind, make_task
from predictor.sync.runner import CycleReport, SyncRunner

NOW = datetime(2031, 3, 16, 12, 0, tzinfo=UTC)
GOOD_TASK = make_task(TaskKind.SCHEDULE_SEASON, 2031)
BAD_TASK = make_task(TaskKind.SEASON_FULL, 2031)
UNREGISTERED_TASK = make_task(TaskKind.STANDINGS, 2031, 1)


def succeed(context, task):
    context.session.add(Season(year=context.now.year))
    return IngestResult(changed=2)


def fail(context, task):
    context.session.add(Season(year=1))
    raise RuntimeError("boom")


@pytest.fixture
def session_factory(engine):
    Base.metadata.create_all(engine)
    return make_session_factory(engine)


@pytest.fixture
def runner(session_factory):
    executors = {TaskKind.SCHEDULE_SEASON: succeed, TaskKind.SEASON_FULL: fail}
    return SyncRunner(
        session_factory,
        jolpica=object(),
        openf1=object(),
        settings=Settings(_env_file=None),
        clock=lambda: NOW,
        executors=executors,
    )


def state_of(session_factory, key):
    with session_factory() as session:
        return session.get(SyncTaskState, key)


def test_success_commits_the_work_and_updates_the_state(runner, session_factory):
    with session_factory() as session:
        session.add(SyncTaskState(key=GOOD_TASK.key, last_status="failed", consecutive_failures=3))
        session.commit()

    report = runner.run_tasks([GOOD_TASK])

    state = state_of(session_factory, GOOD_TASK.key)
    assert (report.tasks_run, report.tasks_failed, report.changed) == (1, 0, 2)
    assert (state.last_status, state.consecutive_failures) == ("ok", 0)
    assert state.last_attempt_at == state.last_success_at == NOW
    with session_factory() as session:
        assert session.get(Season, NOW.year) is not None


def test_failure_rolls_back_and_counts_consecutive_failures(runner, session_factory):
    runner.run_tasks([BAD_TASK])
    report = runner.run_tasks([BAD_TASK])

    state = state_of(session_factory, BAD_TASK.key)
    assert (report.tasks_run, report.tasks_failed) == (1, 1)
    assert report.failed_keys == (BAD_TASK.key,)
    assert (state.last_status, state.consecutive_failures) == ("failed", 2)
    assert state.last_attempt_at == NOW
    assert state.last_success_at is None
    with session_factory() as session:
        assert session.get(Season, 1) is None


def test_a_failing_task_does_not_stop_the_others(runner, session_factory):
    report = runner.run_tasks([BAD_TASK, GOOD_TASK])

    assert (report.tasks_run, report.tasks_failed) == (2, 1)
    assert state_of(session_factory, GOOD_TASK.key).last_status == "ok"
    assert state_of(session_factory, BAD_TASK.key).last_status == "failed"


def test_a_task_without_an_executor_is_skipped_without_a_state_change(
    runner, session_factory, caplog
):
    with caplog.at_level(logging.INFO):
        report = runner.run_tasks([UNREGISTERED_TASK])

    assert report == CycleReport()
    assert state_of(session_factory, UNREGISTERED_TASK.key) is None
    assert any(UNREGISTERED_TASK.key in message for message in caplog.messages)


def test_the_run_is_ok_when_no_task_failed(runner, session_factory):
    run_id = runner.start_run()
    with session_factory() as session:
        assert session.get(SyncRun, run_id).status == "running"

    runner.finish_run(run_id, runner.run_tasks([GOOD_TASK]))

    with session_factory() as session:
        run = session.get(SyncRun, run_id)
    assert (run.status, run.tasks_run, run.tasks_failed) == ("ok", 1, 0)
    assert run.started_at == run.finished_at == NOW
    assert run.error_summary is None


def test_the_run_is_failed_and_names_the_failed_keys(runner, session_factory):
    run_id = runner.start_run()

    runner.finish_run(run_id, runner.run_tasks([GOOD_TASK, BAD_TASK]))

    with session_factory() as session:
        run = session.get(SyncRun, run_id)
    assert (run.status, run.tasks_run, run.tasks_failed) == ("failed", 2, 1)
    assert run.error_summary == f"1 task(s) failed: {BAD_TASK.key}"


def test_a_long_summary_is_truncated_to_500_characters(runner, session_factory):
    run_id = runner.start_run()
    keys = tuple(f"session:2031:{number}:race" for number in range(100))

    runner.finish_run(run_id, CycleReport(tasks_run=100, tasks_failed=100, failed_keys=keys))

    with session_factory() as session:
        summary = session.scalars(select(SyncRun.error_summary)).one()
    assert len(summary) == 500
    assert summary.startswith("100 task(s) failed: session:2031:0:race")
