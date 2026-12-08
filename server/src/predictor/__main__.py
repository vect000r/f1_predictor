import argparse
import sys
from collections.abc import Callable, Sequence

from predictor.logging_setup import configure_logging
from predictor.settings import Settings, get_settings
from predictor.sync.factory import ManagedSyncRunner, create_sync_runner
from predictor.sync.plan import CURRENT_SCHEDULE, full_tasks
from predictor.sync.runner import CycleReport, SyncRunner

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="predictor")
    commands = parser.add_subparsers(dest="command", required=True)
    sync = commands.add_parser("sync", help="run one sync cycle")
    sync.add_argument("--full", action="store_true", help="re-sync every stored season")
    sync.add_argument("--season", type=int, help="limit a full sync to one season")
    return parser


def run_full(runner: SyncRunner, season: int | None) -> CycleReport:
    report = CycleReport()
    seasons = runner.stored_seasons()
    if not seasons:
        report = runner.run_tasks([CURRENT_SCHEDULE])
        seasons = runner.stored_seasons()
    if season is not None:
        seasons = [season]
    tasks = [
        task for task in full_tasks(seasons) if task != CURRENT_SCHEDULE or report.tasks_run == 0
    ]
    rest = runner.run_tasks(tasks)
    return CycleReport(
        tasks_run=report.tasks_run + rest.tasks_run,
        tasks_failed=report.tasks_failed + rest.tasks_failed,
        changed=report.changed + rest.changed,
        failed_keys=(*report.failed_keys, *rest.failed_keys),
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    settings: Settings | None = None,
    runner_factory: Callable[[Settings], ManagedSyncRunner] = create_sync_runner,
) -> int:
    args = build_parser().parse_args(argv)
    if args.season is not None and not args.full:
        build_parser().error("--season needs --full")
    settings = settings or get_settings()
    if args.season is not None and args.season < settings.min_season:
        print(f"season {args.season} is below the minimum season {settings.min_season}")
        return EXIT_USAGE
    configure_logging(settings.log_level)
    runner = runner_factory(settings)
    try:
        report = run_full(runner, args.season) if args.full else runner.run_cycle()
    except Exception as error:
        print(f"sync failed: {type(error).__name__}")
        return EXIT_FAILED
    finally:
        runner.close()
    print(
        f"tasks_run={report.tasks_run} tasks_failed={report.tasks_failed} changed={report.changed}"
    )
    return EXIT_FAILED if report.tasks_failed else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
