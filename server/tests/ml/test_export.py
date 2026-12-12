import hashlib
import json
import sqlite3
import tarfile
from contextlib import closing
from datetime import UTC, datetime

import pytest

from ml.synthetic import CONFIG, SEASONS, seasons, write_report, write_store
from model.factories import PARAMS, quali, race
from predictor.inference.releases import extract_bundle, verify_files
from predictor.inference.store import load_bundle
from predictor.ml.export import LICENCE, current_git_sha, data_cutoff, export_bundle
from predictor.ml.history_source import load_history
from predictor.ml.train import train_final, write_models
from predictor.model.bundle import MODEL_NAMES, read_manifest
from predictor.model.records import History

NAMES = sorted(["history.sqlite", "manifest.json", *(f"{name}.txt" for name in MODEL_NAMES)])
CREATED = datetime(2034, 2, 3, tzinfo=UTC)


def build(root, past=None, built_at="2034-01-01T00:00:00+00:00"):
    root.mkdir(exist_ok=True)
    store_path = root / "history.sqlite"
    write_store(store_path, past or seasons(), built_at)
    write_models(train_final(load_history(store_path), PARAMS, CONFIG), root / "models")
    write_report(root / "report")
    return store_path


def export(root, out="bundle"):
    manifest = export_bundle(
        root / "history.sqlite",
        root / "models",
        root / "report",
        root / out,
        PARAMS,
        "abc123",
        clock=lambda: CREATED,
    )
    return root / out, manifest


def unpack(out, target):
    target.mkdir()
    extract_bundle(out / "bundle.tar.gz", target, set(NAMES), 10_000_000)
    return target


def query(path, statement):
    with closing(sqlite3.connect(path)) as database:
        return database.execute(statement).fetchall()


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    root = tmp_path_factory.mktemp("export")
    unraced = race(SEASONS[-1], 7)
    past = seasons()
    store_path = build(root, History.of([*past.races, unraced], past.entries))
    with closing(sqlite3.connect(store_path)) as database:
        database.execute("CREATE TABLE t_sessions (session_key INTEGER PRIMARY KEY)")
        database.execute("INSERT INTO t_sessions VALUES (7)")
        database.execute("CREATE TABLE scratch (value TEXT)")
        database.commit()
    return export(root)


def test_archive_holds_only_plain_top_level_files(exported):
    out, _ = exported

    with tarfile.open(out / "bundle.tar.gz") as archive:
        members = archive.getmembers()

    assert [member.name for member in members] == NAMES
    assert all(member.isreg() for member in members)
    assert {(member.mode, member.mtime) for member in members} == {(0o644, 0)}


def test_the_app_can_load_the_bundle(exported, tmp_path):
    out, published = exported
    content = unpack(out, tmp_path / "content")
    manifest = read_manifest(content / "manifest.json")

    verify_files(content, published["files"])
    loaded = load_bundle(content, "model-test")

    assert set(loaded.boosters) == set(MODEL_NAMES)
    assert manifest.git_sha == "abc123"
    assert manifest.created_at == CREATED
    assert manifest.licence == LICENCE
    assert manifest.feature_params["era_start_years"] == list(PARAMS.era_start_years)
    assert set(manifest.calibration) == {"temperature", "dnf"}
    assert set(manifest.points) == {"race", "sprint"}
    assert manifest.metrics["gate"]["passed"]


def test_sibling_manifest_describes_the_archive(exported):
    out, published = exported
    archive = (out / "bundle.tar.gz").read_bytes()

    assert json.loads((out / "manifest.json").read_text()) == published
    assert published["bundle_sha256"] == hashlib.sha256(archive).hexdigest()
    assert published["bundle_bytes"] == len(archive)
    assert sorted(path.name for path in out.iterdir()) == ["bundle.tar.gz", "manifest.json"]


def test_data_cutoff_is_the_latest_race_with_results(exported):
    _, published = exported

    assert (published["data_cutoff"]["season"], published["data_cutoff"]["round"]) == (
        SEASONS[-1],
        6,
    )


def test_data_cutoff_skips_a_race_that_only_has_qualifying(tmp_path):
    past = seasons()
    upcoming = race(SEASONS[-1], 7)
    entry = quali(upcoming, "d1", "t1", 1)
    store_path = tmp_path / "history.sqlite"
    write_store(store_path, History.of([*past.races, upcoming], [*past.entries, entry]))

    assert data_cutoff(store_path)["round"] == 6


def test_history_keeps_only_history_and_telemetry_tables(exported, tmp_path):
    out, _ = exported
    history = unpack(out, tmp_path / "content") / "history.sqlite"

    tables = {
        name for (name,) in query(history, "SELECT name FROM sqlite_master WHERE type='table'")
    }

    assert "scratch" not in tables
    assert {"h_races", "h_entries", "h_meta", "t_sessions"} <= tables
    assert query(history, "SELECT session_key FROM t_sessions") == [(7,)]
    assert query(history, "SELECT key FROM h_meta") == [("dump_sha256",)]


def test_the_same_data_gives_the_same_bundle(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    build(first, built_at="2034-01-01T00:00:00+00:00")
    build(second, built_at="2034-01-08T00:00:00+00:00")

    _, one = export(first)
    _, two = export(second)

    assert one["files"] == two["files"]
    assert one["bundle_sha256"] == two["bundle_sha256"]


def test_models_of_another_feature_schema_are_refused(tmp_path):
    build(tmp_path)
    summary = tmp_path / "models" / "train.json"
    summary.write_text(json.dumps({**json.loads(summary.read_text()), "feature_schema": 0}))

    with pytest.raises(ValueError, match="feature schema"):
        export(tmp_path)


def test_a_store_without_results_is_refused(tmp_path):
    build(tmp_path)
    with closing(sqlite3.connect(tmp_path / "history.sqlite")) as database:
        database.execute("DELETE FROM h_entries")
        database.commit()

    with pytest.raises(ValueError, match="no race results"):
        export(tmp_path)


def test_git_sha_comes_from_the_environment_or_the_checkout():
    assert current_git_sha({"GITHUB_SHA": "feed"}) == "feed"
    assert len(current_git_sha({})) == 40
