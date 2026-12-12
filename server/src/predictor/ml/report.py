import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from predictor.ml import params
from predictor.ml.backtest import (
    BASELINE_FORM,
    BASELINE_QUALIFYING,
    BacktestResult,
    Checkpoint,
    RaceScores,
    choose_objective,
)
from predictor.ml.prob_metrics import summarise_probabilities
from predictor.model.features import FEATURE_SCHEMA_VERSION, RACE_POST, RACE_PRE
from predictor.predictions import championship
from predictor.predictions.race import METRIC_PRECISION, mean, summarise

GATE_BASELINES = {RACE_POST: BASELINE_QUALIFYING, RACE_PRE: BASELINE_FORM}
GATE_RULES = {
    "mean_abs_position_error": ("<", lambda model, baseline: model < baseline),
    "spearman_mean": (">", lambda model, baseline: model > baseline),
    "winner_hit_rate": (">=", lambda model, baseline: model >= baseline),
    "podium_overlap": (">=", lambda model, baseline: model >= baseline),
}
CHAMPIONSHIP_MODEL = "model"
CHAMPIONSHIP_BASELINE = "v1_projection"
CHAMPIONSHIP_METRIC = "mean_abs_points_error"
NDCG_NAMES = tuple(f"ndcg@{cutoff}" for cutoff in params.NDCG_CUTOFFS)
COLUMNS = ("races", *GATE_RULES, *NDCG_NAMES)


def metrics(races: Sequence[RaceScores]) -> dict[str, dict]:
    table = {}
    for name in races[0].contenders if races else ():
        scores = [race.contenders[name] for race in races]
        table[name] = asdict(summarise([score.evaluation for score in scores])) | {
            f"ndcg@{cutoff}": round(mean([s.ndcg[cutoff] for s in scores]), METRIC_PRECISION)
            for cutoff in params.NDCG_CUTOFFS
        }
    return table


def championship_metrics(checkpoints: Sequence[Checkpoint]) -> dict[str, dict]:
    if not checkpoints:
        return {}
    contenders = {
        CHAMPIONSHIP_MODEL: [(c.model, c.model_brier) for c in checkpoints],
        CHAMPIONSHIP_BASELINE: [(c.projection, c.projection_brier) for c in checkpoints],
    }
    return {
        name: asdict(championship.summarise([evaluation for evaluation, _ in values]))
        | {"champion_brier": round(mean([brier for _, brier in values]), METRIC_PRECISION)}
        for name, values in contenders.items()
    }


def championship_section(checkpoints: Sequence[Checkpoint]) -> dict:
    return {
        "overall": championship_metrics(checkpoints),
        "seasons": {
            str(season): championship_metrics([c for c in checkpoints if c.season == season])
            for season in sorted({c.season for c in checkpoints})
        },
    }


def championship_check(overall: dict) -> dict:
    model = overall.get(CHAMPIONSHIP_MODEL, {}).get(CHAMPIONSHIP_METRIC)
    baseline = overall.get(CHAMPIONSHIP_BASELINE, {}).get(CHAMPIONSHIP_METRIC)
    return {
        "model": "championship",
        "baseline": CHAMPIONSHIP_BASELINE,
        "metric": CHAMPIONSHIP_METRIC,
        "rule": "<",
        "value": model,
        "baseline_value": baseline,
        "passed": model is not None and baseline is not None and model < baseline,
    }


def gate(models: dict[str, dict], objective: str, championship_overall: dict) -> dict:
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
    checks.append(championship_check(championship_overall))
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
    title_race = championship_section(result.checkpoints)
    return {
        "feature_schema": FEATURE_SCHEMA_VERSION,
        "step": result.step,
        "test_seasons": list(result.test_seasons),
        "objective": objective,
        "label_depth": params.LABEL_DEPTH,
        "label_gain": list(params.LABEL_GAIN),
        "models": models,
        "probabilities": {
            mode: summarise_probabilities(observations)
            for mode, observations in result.probabilities.items()
        },
        "championship": title_race,
        "gate": gate(models, objective, title_race["overall"]),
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


def probability_lines(probabilities: dict) -> list[str]:
    lines = []
    for mode, targets in probabilities.items():
        lines += ["", f"## {mode}: probabilities", ""]
        rows = []
        for target, data in targets.items():
            flag = "yes" if data["miscalibrated"] else "no"
            for season, values in [("all", data["overall"]), *data["seasons"].items()]:
                rows.append(
                    [
                        target,
                        season,
                        values["model"]["brier"],
                        values["frequency"]["brier"],
                        values["model"]["log_loss"],
                        values["frequency"]["log_loss"],
                        data["slope"] if season == "all" else "",
                        flag if season == "all" else "",
                    ]
                )
        header = [
            "target",
            "season",
            "brier",
            "frequency brier",
            "log loss",
            "frequency log loss",
            "slope",
            "miscalibrated",
        ]
        lines += table(header, rows)
        for target, data in targets.items():
            lines += ["", f"### {mode}: {target} reliability", ""]
            lines += table(
                ["bin", "count", "predicted", "observed"],
                [
                    [
                        f"{row['from']:.1f}-{row['to']:.1f}",
                        row["count"],
                        *(
                            None if row[name] is None else round(row[name], METRIC_PRECISION)
                            for name in ("predicted", "observed")
                        ),
                    ]
                    for row in data["reliability"]
                ],
            )
    return lines


def championship_lines(section: dict) -> list[str]:
    if not section["overall"]:
        return ["", "## Championship", "", "No completed test season."]
    rows = [
        [season, name, *values.values()]
        for season, contenders in [("all", section["overall"]), *section["seasons"].items()]
        for name, values in contenders.items()
    ]
    header = ["season", "predictor", *section["overall"][CHAMPIONSHIP_MODEL]]
    return ["", "## Championship", "", *table(header, rows)]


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
    lines += championship_lines(report["championship"])
    lines += probability_lines(report["probabilities"])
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
