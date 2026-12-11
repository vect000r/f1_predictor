import datetime as dt

import pytest

from predictor.settings import Settings
from predictor.sync import executors
from predictor.sync.executors import EXECUTORS, ExecutionContext
from predictor.sync.factory import create_sync_runner
from predictor.sync.plan import TaskKind, TaskState, make_task, plan_tasks
from predictor.sync.policy import SyncPolicy

NOW = dt.datetime(2030, 6, 1, 12, 0, tzinfo=dt.UTC)
HOUR = dt.timedelta(hours=1)
KEY = "model:refresh"


def planned_keys(policy, states):
    return [task.key for task in plan_tasks(NOW, [], states, 2018, {}, policy)]


@pytest.mark.parametrize(("age", "due"), [(11 * HOUR, False), (12 * HOUR, True)])
def test_model_refresh_is_planned_once_per_interval(age, due):
    policy = SyncPolicy(model_refresh_interval=12 * HOUR)
    states = {KEY: TaskState(last_success_at=NOW - age, last_attempt_at=NOW - age)}

    assert (KEY in planned_keys(policy, states)) is due


def test_model_refresh_is_planned_when_it_never_ran():
    assert KEY in planned_keys(SyncPolicy(model_refresh_interval=12 * HOUR), {})


def test_model_refresh_is_off_without_an_interval():
    assert KEY not in planned_keys(SyncPolicy(), {})


def test_policy_rejects_a_zero_interval():
    with pytest.raises(ValueError, match="model_refresh_interval"):
        SyncPolicy(model_refresh_interval=dt.timedelta(0))


def test_the_app_runner_plans_with_the_configured_interval():
    settings = Settings(_env_file=None, model_refresh_hours=6)

    runner = create_sync_runner(settings)

    assert runner._policy.model_refresh_interval == 6 * HOUR
    runner.close()


@pytest.mark.parametrize(("installed", "changed"), [(True, 1), (False, 0)])
def test_executor_reports_whether_a_bundle_was_installed(monkeypatch, installed, changed):
    settings = Settings(_env_file=None)
    seen = []
    monkeypatch.setattr(executors, "refresh_model", lambda s: seen.append(s) or installed)
    context = ExecutionContext(None, None, None, settings, NOW)

    result = EXECUTORS[TaskKind.MODEL_REFRESH](context, make_task(TaskKind.MODEL_REFRESH))

    assert result.changed == changed
    assert seen == [settings]
