import argparse
import csv
import io
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from predictor.logging_setup import configure_logging
from predictor.ml.backfill import run_backfill, run_backfill_with_telemetry
from predictor.ml.history_source import load_history
from predictor.ml.telemetry_backfill import run_telemetry_backfill
from predictor.model.features import FEATURE_NAMES, RACE_PRE, FeatureParams, build_matrix
from predictor.settings import Settings, get_settings

EXIT_OK = 0
EXIT_FAILED = 1
DEFAULT_STORE = Path("var/history.sqlite")


@dataclass(frozen=True)
class Command:
    help: str
    configure: Callable[[argparse.ArgumentParser], None]
    run: Callable[[argparse.Namespace, Settings], str]


def configure_backfill(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--dump-cache", type=Path, help="keep and reuse the downloaded dump")
    parser.add_argument("--no-topup", action="store_true", help="skip the API top-up")
    parser.add_argument("--with-telemetry", action="store_true", help="add OpenF1 aggregates")


def backfill(args: argparse.Namespace, settings: Settings) -> str:
    def build():
        return run_backfill(settings, args.store, args.dump_cache, not args.no_topup)

    if args.with_telemetry:
        report, telemetry_report = run_backfill_with_telemetry(settings, args.store, build)
        extra = f"\n{telemetry_report.summary()}"
    else:
        report, extra = build(), ""
    return (
        f"seasons={report.seasons} races={report.races} entries={report.entries} "
        f"skipped={report.skipped} dump_sha256={report.dump_sha256[:12]}{extra}"
    )


def configure_telemetry(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--season", type=int, help="only this season")
    parser.add_argument("--refresh", action="store_true", help="fetch finished sessions again")


def telemetry(args: argparse.Namespace, settings: Settings) -> str:
    return run_telemetry_backfill(settings, args.store, args.season, args.refresh).summary()


def configure_features(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--mode", choices=sorted(FEATURE_NAMES), default=RACE_PRE)


def features(args: argparse.Namespace, settings: Settings) -> str:
    history = load_history(args.store)
    key = (args.season, args.round)
    target = next((race for race in history.races if race.key == key), None)
    if target is None:
        raise LookupError(f"race {args.season}/{args.round} is not in the store")
    params = FeatureParams(settings.ml_era_start_years, settings.ml_form_half_life_races)
    matrix = build_matrix(history, target, args.mode, params)
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["driver_id", *FEATURE_NAMES[args.mode]])
    for driver_id, row in zip(matrix.driver_ids, matrix.X, strict=True):
        writer.writerow([driver_id, *(f"{value:g}" for value in row)])
    return output.getvalue().rstrip("\n")


COMMANDS = {
    "backfill": Command("build the training history store", configure_backfill, backfill),
    "telemetry": Command("add OpenF1 telemetry aggregates", configure_telemetry, telemetry),
    "features": Command("print the feature matrix of one race", configure_features, features),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="predictor.ml")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, command in COMMANDS.items():
        command.configure(commands.add_parser(name, help=command.help))
    return parser


def main(argv: Sequence[str] | None = None, *, settings: Settings | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    try:
        summary = COMMANDS[args.command].run(args, settings)
    except Exception as error:
        print(f"{args.command} failed: {type(error).__name__}")
        return EXIT_FAILED
    print(summary)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
