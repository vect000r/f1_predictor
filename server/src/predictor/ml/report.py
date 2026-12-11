import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from predictor.ml import params
from predictor.ml.backtest import (
    BASELINE_FORM,
    BASELINE_QUALIFYING,
    BacktestResult,
    RaceScores,
    Validation,
)
from predictor.model.features import FEATURE_SCHEMA_VERSION, RACE_POST, RACE_PRE
from predictor.predictions.race import METRIC_PRECISION, mean, summarise

GATE_BASELINES = {RACE_POST: BASELINE_QUALIFYING, RACE_PRE: BASELINE_FORM}
GATE_RULES = {
    "mean_abs_position_error": ("<", lambda model, baseline: model < baseline),
    "spearman_mean": (">", lambda model, baseline: model > baseline),
    "winner_hit_rate": (">=", lambda model, baseline: model >= baseline),
    "podium_overlap": (">=", lambda model, baseline: model >= baseline),
}
NDCG_NAMES = tuple(f"ndcg@{cutoff}" for cutoff in params.NDCG_CUTOFFS)
COLUMNS = ("races", *GATE_RULES, *NDCG_NAMES)


def choose_objective(validations: Sequence[Validation]) -> str:
    scores = {
        objective: [
            v.score for v in validations if v.mode == RACE_POST and v.objective == objective
        ]
        for objective in params.OBJECTIVES
    }
    if not all(scores.values()):
        raise ValueError("no validation runs to choose an objective from")
    return max(params.OBJECTIVES, key=lambda objective: mean(scores[objective]))


def metrics(races: Sequence[RaceScores]) -> dict[str, dict]:
    table = {}
    for name in races[0].contenders if races else ():
        scores = [race.contenders[name] for race in races]
        table[name] = asdict(summarise([score.evaluation for score in scores])) | {
            f"ndcg@{cutoff}": round(mean([s.ndcg[cutoff] for s in scores]), METRIC_PRECISION)
            for cutoff in params.NDCG_CUTOFFS
        }
    return table


def gate(models: dict[str, dict], objective: str) -> dict:
    checks = []
    for mode, baseline_name in GATE_BASELINES.items():
        overall = models.get(mode, {}).get("overall", {})
        for metric, (rule, passes) in GATE_RULES.items():
            model = overall.get(objective, {}).get(metric)
            baseline = overall.get(baseline_name, {}).get(metric)
            checks.append(
                {
                    "model": mode,
                    "baseline": baseline_name,
                    "metric": metric,
                    "rule": rule,
                    "value": model,
                    "baseline_value": baseline,
                    "passed": model is not None
                    and baseline is not None
                    and passes(model, baseline),
                }
            )
    return {"passed": all(check["passed"] for check in checks), "checks": checks}


def build_report(result: BacktestResult) -> dict:
    objective = choose_objective(result.validations)
    models = {}
    for mode, races in result.races.items():
        seasons = sorted({race.season for race in races})
        models[mode] = {
            "overall": metrics(races),
            "seasons": {
                str(season): metrics([race for race in races if race.season == season])
                for season in seasons
            },
            "validation": [asdict(v) for v in result.validations if v.mode == mode],
        }
    return {
        "feature_schema": FEATURE_SCHEMA_VERSION,
        "step": result.step,
        "test_seasons": list(result.test_seasons),
        "objective": objective,
        "label_depth": params.LABEL_DEPTH,
        "label_gain": list(params.LABEL_GAIN),
        "models": models,
        "gate": gate(models, objective),
    }


def table(header: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    lines = [header, ["---"] * len(header), *rows]
    return [
        "| " + " | ".join("-" if cell is None else str(cell) for cell in line) + " |"
        for line in lines
    ]


def contender_table(contenders: dict[str, dict]) -> list[str]:
    rows = [[name, *(values[column] for column in COLUMNS)] for name, values in contenders.items()]
    return table(["predictor", *COLUMNS], rows)


def render_markdown(report: dict) -> str:
    verdict = "passed" if report["gate"]["passed"] else "failed"
    lines = [
        "# Walk-forward backtest",
        "",
        f"- Test seasons: {', '.join(map(str, report['test_seasons']))}",
        f"- Step: {report['step']}",
        f"- Chosen objective: {report['objective']}",
        f"- Gate: **{verdict}**",
        f"- Relevance: position p scores {report['label_depth'] + 1} - p, others 0",
        f"- Label gain by relevance: {report['label_gain']}",
        "",
        "## Gate",
        "",
        *table(
            ["model", "baseline", "metric", "rule", "value", "baseline value", "passed"],
            [list(check.values()) for check in report["gate"]["checks"]],
        ),
    ]
    for mode, data in report["models"].items():
        if not data["overall"]:
            lines += ["", f"## {mode}", "", "No test races."]
            continue
        lines += ["", f"## {mode}: overall", "", *contender_table(data["overall"])]
        for season, contenders in data["seasons"].items():
            lines += ["", f"### {mode}: {season}", "", *contender_table(contenders)]
        lines += [
            "",
            f"### {mode}: validation",
            "",
            *table(
                ["objective", "season", "ndcg@10", "iterations"],
                [
                    [
                        v["objective"],
                        v["season"],
                        round(v["score"], METRIC_PRECISION),
                        v["iterations"],
                    ]
                    for v in data["validation"]
                ],
            ),
        ]
    return "\n".join(lines) + "\n"


def write_report(report: dict, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "backtest.json").write_text(json.dumps(report, indent=2) + "\n")
    (directory / "backtest.md").write_text(render_markdown(report))
