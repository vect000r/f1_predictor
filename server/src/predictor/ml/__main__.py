import argparse
import csv
import io
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from predictor.logging_setup import configure_logging
from predictor.ml import params
from predictor.ml.backfill import run_backfill, run_backfill_with_telemetry
from predictor.ml.backtest import STEP_RACE, STEPS, run_backtest
from predictor.ml.export import BUNDLE_NAME, current_git_sha, export_bundle
from predictor.ml.history_source import load_history
from predictor.ml.report import build_report, write_report
from predictor.ml.telemetry_backfill import run_telemetry_backfill
from predictor.ml.train import train_final, write_models
from predictor.ml.train_config import TrainConfig
from predictor.model.features import FEATURE_NAMES, RACE_PRE, FeatureParams, build_matrix
from predictor.settings import Settings, get_settings

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_GATE_FAILED = 3
DEFAULT_STORE = Path("var/history.sqlite")


@dataclass(frozen=True)
class Outcome:
    summary: str
    code: int = EXIT_OK


@dataclass(frozen=True)
class Command:
    help: str
    configure: Callable[[argparse.ArgumentParser], None]
    run: Callable[[argparse.Namespace, Settings], str | Outcome]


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


def feature_params(settings: Settings) -> FeatureParams:
    return FeatureParams(settings.ml_era_start_years, settings.ml_form_half_life_races)


def features(args: argparse.Namespace, settings: Settings) -> str:
    history = load_history(args.store)
    key = (args.season, args.round)
    target = next((race for race in history.races if race.key == key), None)
    if target is None:
        raise LookupError(f"race {args.season}/{args.round} is not in the store")
    matrix = build_matrix(history, target, args.mode, feature_params(settings))
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["driver_id", *FEATURE_NAMES[args.mode]])
    for driver_id, row in zip(matrix.driver_ids, matrix.X, strict=True):
        writer.writerow([driver_id, *(f"{value:g}" for value in row)])
    return output.getvalue().rstrip("\n")


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def configure_backtest(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--test-seasons", type=positive, default=params.DEFAULT_TEST_SEASONS)
    parser.add_argument("--step", choices=STEPS, default=STEP_RACE)


def backtest(args: argparse.Namespace, settings: Settings) -> str:
    result = run_backtest(
        load_history(args.store),
        feature_params(settings),
        settings.race_form_window,
        args.test_seasons,
        args.step,
        simulations=settings.ml_simulations,
    )
    report = build_report(result)
    write_report(report, args.out)
    races = {mode: len(scored) for mode, scored in result.races.items()}
    verdict = "passed" if report["gate"]["passed"] else "failed"
    return f"objective={report['objective']} gate={verdict} races={races}"


def configure_train(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--out", type=Path, required=True)


def train(args: argparse.Namespace, settings: Settings) -> str:
    training = train_final(load_history(args.store), feature_params(settings), TrainConfig())
    write_models(training, args.out)
    iterations = {mode: ranker.iterations for mode, ranker in training.models.items()}
    return f"objective={training.objective} iterations={iterations}"


def configure_export(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--models", type=Path, required=True, help="output of train")
    parser.add_argument("--report", type=Path, required=True, help="output of backtest")
    parser.add_argument("--out", type=Path, required=True)


def export(args: argparse.Namespace, settings: Settings) -> str:
    manifest = export_bundle(
        args.store,
        args.models,
        args.report,
        args.out,
        feature_params(settings),
        current_git_sha(),
    )
    cutoff = manifest["data_cutoff"]
    return (
        f"bundle={args.out / BUNDLE_NAME} bytes={manifest['bundle_bytes']} "
        f"sha256={manifest['bundle_sha256'][:12]} "
        f"data_cutoff={cutoff['season']}/{cutoff['round']}"
    )


def configure_pipeline(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--dump-cache", type=Path, help="keep and reuse the downloaded dump")
    parser.add_argument("--with-telemetry", action="store_true", help="add OpenF1 aggregates")


def pipeline(args: argparse.Namespace, settings: Settings) -> Outcome:
    report, models = args.work / "report", args.work / "models"
    steps = (
        (
            backfill,
            {
                "dump_cache": args.dump_cache,
                "no_topup": False,
                "with_telemetry": args.with_telemetry,
            },
        ),
        (backtest, {"out": report, "test_seasons": params.DEFAULT_TEST_SEASONS, "step": STEP_RACE}),
        (train, {"out": models}),
        (export, {"models": models, "report": report, "out": args.work / "bundle"}),
    )
    for step, options in steps:
        print(step(argparse.Namespace(store=args.store, **options), settings), flush=True)
    verdict = json.loads((report / "backtest.json").read_text(encoding="utf-8"))["gate"]
    if verdict["passed"]:
        return Outcome("gate passed")
    return Outcome("gate failed, the bundle must not be released", EXIT_GATE_FAILED)


COMMANDS = {
    "backfill": Command("build the training history store", configure_backfill, backfill),
    "telemetry": Command("add OpenF1 telemetry aggregates", configure_telemetry, telemetry),
    "features": Command("print the feature matrix of one race", configure_features, features),
    "backtest": Command("walk-forward backtest with the ship gate", configure_backtest, backtest),
    "train": Command("train the final models", configure_train, train),
    "export": Command("pack the model bundle", configure_export, export),
    "pipeline": Command("backfill, backtest, train and export", configure_pipeline, pipeline),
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
        result = COMMANDS[args.command].run(args, settings)
    except Exception as error:
        print(f"{args.command} failed: {type(error).__name__}")
        return EXIT_FAILED
    outcome = result if isinstance(result, Outcome) else Outcome(result)
    print(outcome.summary)
    return outcome.code


if __name__ == "__main__":
    sys.exit(main())
