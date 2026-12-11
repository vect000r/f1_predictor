import sqlite3
import tarfile
from contextlib import closing

import pytest

from ml.synthetic import CONFIG, seasons, write_report, write_store
from predictor.ml import __main__ as cli
from predictor.ml import backfill
from predictor.ml.telemetry_backfill import TelemetryReport
from predictor.settings import Settings


def run(tmp_path, *flags):
    arguments = ["pipeline", "--store", str(tmp_path / "history.sqlite")]
    arguments += ["--work", str(tmp_path / "work"), *flags]
    return cli.main(arguments, settings=Settings())


def stub_steps(monkeypatch, passed, calls):
    def step(name):
        def call(args, settings):
            calls.append((name, args))
            if name == "backtest":
                write_report(args.out, passed)
            return name

        monkeypatch.setattr(cli, name, call)

    for name in ("backfill", "backtest", "train", "export"):
        step(name)


@pytest.mark.parametrize(("passed", "code"), [(True, 0), (False, 3)])
def test_exit_code_follows_the_gate_and_the_bundle_is_always_built(
    tmp_path, monkeypatch, passed, code
):
    calls = []
    stub_steps(monkeypatch, passed, calls)

    assert run(tmp_path, "--dump-cache", str(tmp_path / "dump")) == code

    assert [name for name, _ in calls] == ["backfill", "backtest", "train", "export"]
    options = dict(calls)
    assert options["backfill"].dump_cache == tmp_path / "dump"
    assert not options["backfill"].with_telemetry
    assert not options["backfill"].no_topup
    assert options["backtest"].step == "race"
    assert options["export"].models == options["train"].out
    assert options["export"].report == options["backtest"].out


def test_a_failing_step_stops_the_pipeline(tmp_path, monkeypatch, capsys):
    calls = []
    stub_steps(monkeypatch, True, calls)

    def fail(args, settings):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "train", fail)

    assert run(tmp_path) == 1

    assert [name for name, _ in calls] == ["backfill", "backtest"]
    assert "pipeline failed: RuntimeError" in capsys.readouterr().out


def test_telemetry_flag_reaches_the_backfill_and_the_bundle(tmp_path, monkeypatch):
    def build(settings, store_path, dump_cache, with_topup):
        write_store(store_path, seasons())
        return backfill.BackfillReport(4, 24, 384, 0, "0" * 64)

    def telemetry(settings, store_path):
        with closing(sqlite3.connect(store_path)) as database:
            database.execute("CREATE TABLE t_weather (session_key INTEGER)")
            database.commit()
        return TelemetryReport(sessions=1)

    monkeypatch.setattr(cli, "run_backfill", build)
    monkeypatch.setattr(
        cli,
        "run_backfill_with_telemetry",
        lambda settings, path, rebuild: backfill.run_backfill_with_telemetry(
            settings, path, rebuild, telemetry
        ),
    )
    monkeypatch.setattr(
        cli, "run_backtest", lambda *args, **options: type("Result", (), {"races": {}})()
    )
    monkeypatch.setattr(
        cli, "build_report", lambda result: {"objective": "lambdarank", "gate": {"passed": True}}
    )
    monkeypatch.setattr(cli, "write_report", lambda report, out: write_report(out))
    monkeypatch.setattr(cli, "TrainConfig", lambda: CONFIG)

    assert run(tmp_path, "--with-telemetry") == 0

    with tarfile.open(tmp_path / "work" / "bundle" / "bundle.tar.gz") as archive:
        archive.extract("history.sqlite", tmp_path / "content", filter="data")
    with closing(sqlite3.connect(tmp_path / "content" / "history.sqlite")) as database:
        tables = {name for (name,) in database.execute("SELECT name FROM sqlite_master")}
    assert "t_weather" in tables
