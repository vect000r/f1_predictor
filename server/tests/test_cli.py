import pytest

from predictor.__main__ import main
from predictor.settings import Settings
from predictor.sync.plan import CURRENT_SCHEDULE, TaskKind, make_task
from predictor.sync.runner import CycleReport

MIN_SEASON = 2030
SETTINGS = Settings(_env_file=None, min_season=MIN_SEASON)


class FakeRunner:
    def __init__(self, seasons=(), fail_keys=(), seasons_after_schedule=()):
        self.seasons = list(seasons)
        self.seasons_after_schedule = list(seasons_after_schedule)
        self.fail_keys = set(fail_keys)
        self.batches = []
        self.cycles = 0
        self.closed = False

    def stored_seasons(self):
        return list(self.seasons)

    def run_tasks(self, tasks):
        self.batches.append([task.key for task in tasks])
        if CURRENT_SCHEDULE in tasks:
            self.seasons = self.seasons_after_schedule
        failed = [task.key for task in tasks if task.key in self.fail_keys]
        return CycleReport(len(tasks), len(failed), len(tasks), tuple(failed))

    def run_cycle(self):
        self.cycles += 1
        return CycleReport(2, 0, 5)

    def close(self):
        self.closed = True


def run_cli(runner, *argv):
    return main(list(argv), settings=SETTINGS, runner_factory=lambda settings: runner)


def test_a_plain_sync_runs_one_cycle_and_prints_the_summary(capsys):
    runner = FakeRunner()

    code = run_cli(runner, "sync")

    assert (code, runner.cycles, runner.closed) == (0, 1, True)
    assert capsys.readouterr().out.strip() == "tasks_run=2 tasks_failed=0 changed=5"


def test_a_failed_task_gives_exit_code_one(capsys):
    key = make_task(TaskKind.SEASON_FULL, MIN_SEASON).key
    runner = FakeRunner(seasons=[MIN_SEASON], fail_keys=[key])

    code = run_cli(runner, "sync", "--full")

    assert code == 1
    assert "tasks_failed=1" in capsys.readouterr().out


def test_full_sync_runs_the_schedule_and_every_stored_season():
    runner = FakeRunner(seasons=[MIN_SEASON, MIN_SEASON + 1])

    code = run_cli(runner, "sync", "--full")

    assert code == 0
    assert runner.batches == [["schedule:current", f"full:{MIN_SEASON}", f"full:{MIN_SEASON + 1}"]]


def test_full_sync_on_an_empty_database_runs_the_schedule_first_once():
    runner = FakeRunner(seasons_after_schedule=[MIN_SEASON])

    run_cli(runner, "sync", "--full")

    assert runner.batches == [["schedule:current"], [f"full:{MIN_SEASON}"]]


def test_full_sync_can_be_limited_to_one_season():
    runner = FakeRunner(seasons=[MIN_SEASON, MIN_SEASON + 1])

    run_cli(runner, "sync", "--full", "--season", str(MIN_SEASON + 1))

    assert runner.batches == [["schedule:current", f"full:{MIN_SEASON + 1}"]]


def test_a_season_below_the_minimum_exits_with_two(capsys):
    runner = FakeRunner(seasons=[MIN_SEASON])

    code = run_cli(runner, "sync", "--full", "--season", str(MIN_SEASON - 1))

    assert (code, runner.batches) == (2, [])
    assert capsys.readouterr().out.strip()


def test_a_season_without_full_is_a_usage_error():
    with pytest.raises(SystemExit) as stopped:
        run_cli(FakeRunner(), "sync", "--season", str(MIN_SEASON))

    assert stopped.value.code == 2


def test_an_unexpected_error_prints_only_the_class_name(capsys):
    class Broken(FakeRunner):
        def run_cycle(self):
            raise RuntimeError("secret detail")

    runner = Broken()

    code = run_cli(runner, "sync")

    output = capsys.readouterr().out
    assert (code, runner.closed) == (1, True)
    assert "RuntimeError" in output
    assert "secret detail" not in output
