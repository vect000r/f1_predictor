import json

import pytest

from ml.synthetic import CONFIG, seasons
from model.factories import PARAMS
from predictor.ml import __main__ as cli
from predictor.ml import params, report
from predictor.ml.backtest import Validation, run_backtest

BASELINE = {
    "mean_abs_position_error": 3.0,
    "spearman_mean": 0.6,
    "winner_hit_rate": 0.5,
    "podium_overlap": 0.6,
}
BETTER = BASELINE | {"mean_abs_position_error": 2.9, "spearman_mean": 0.61}


def models(post, pre):
    return {
        "race_post": {"overall": {"lambdarank": post, "qualifying": BASELINE}},
        "race_pre": {"overall": {"lambdarank": pre, "form": BASELINE}},
    }


def test_gate_passes_when_both_models_beat_their_baselines():
    verdict = report.gate(models(BETTER, BETTER), "lambdarank")

    assert verdict["passed"]
    assert len(verdict["checks"]) == 8


@pytest.mark.parametrize(
    ("metric", "value"),
    [
        ("mean_abs_position_error", 3.0),
        ("spearman_mean", 0.6),
        ("winner_hit_rate", 0.49),
        ("podium_overlap", 0.59),
    ],
)
def test_gate_fails_on_any_single_check(metric, value):
    verdict = report.gate(models(BETTER, BETTER | {metric: value}), "lambdarank")

    assert not verdict["passed"]
    assert [(c["model"], c["metric"]) for c in verdict["checks"] if not c["passed"]] == [
        ("race_pre", metric)
    ]


def test_gate_fails_without_test_races():
    assert not report.gate({}, "lambdarank")["passed"]


def test_objective_follows_the_race_post_validation_scores():
    validations = [
        Validation("race_post", "lambdarank", 2031, 0.80, 5),
        Validation("race_post", "rank_xendcg", 2031, 0.85, 5),
        Validation("race_pre", "lambdarank", 2031, 0.99, 5),
    ]

    assert report.choose_objective(validations) == "rank_xendcg"


@pytest.fixture(scope="module")
def built():
    result = run_backtest(seasons(), PARAMS, 3, test_seasons=1, step="season", config=CONFIG)
    return report.build_report(result)


def test_report_has_tables_per_season_and_overall(built, tmp_path):
    report.write_report(built, tmp_path)

    saved = json.loads((tmp_path / "backtest.json").read_text())
    assert saved["objective"] in params.OBJECTIVES
    assert saved["label_gain"] == list(params.LABEL_GAIN)
    assert set(saved["gate"]) == {"passed", "checks"}
    assert set(saved["models"]) == {"race_pre", "race_post", "quali"}
    post = saved["models"]["race_post"]
    assert set(post["seasons"]) == {"2032", "2033"}
    assert post["overall"]["qualifying"]["races"] == 12
    assert set(post["overall"]["lambdarank"]) == set(report.COLUMNS)
    text = (tmp_path / "backtest.md").read_text()
    for heading in ("## Gate", "## race_post: overall", "### race_post: 2033", "Label gain"):
        assert heading in text


def test_markdown_says_when_a_model_had_no_test_races(built):
    empty = built | {
        "models": {"quali": {"overall": {}, "seasons": {}, "validation": []}},
    }

    assert "No test races." in report.render_markdown(empty)


@pytest.mark.parametrize("passed", [True, False])
def test_backtest_command_exits_zero_whatever_the_gate_says(
    passed, built, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(cli, "load_history", lambda path: None)
    monkeypatch.setattr(cli, "run_backtest", lambda *args: type("R", (), {"races": {}})())
    monkeypatch.setattr(cli, "build_report", lambda result: built | {"gate": gate_of(passed)})

    code = cli.main(["backtest", "--out", str(tmp_path)])

    assert code == 0
    assert f"gate={'passed' if passed else 'failed'}" in capsys.readouterr().out
    assert (tmp_path / "backtest.json").exists()


def gate_of(passed):
    return {"passed": passed, "checks": []}
