import gzip
import json
import os
import sqlite3
import subprocess
import tarfile
import tempfile
from collections.abc import Callable, Mapping
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from predictor.ml.dump import file_sha256
from predictor.model.bundle import (
    FORMAT,
    HISTORY_NAME,
    MANIFEST_NAME,
    MODEL_NAMES,
    write_manifest,
)
from predictor.model.features import FEATURE_SCHEMA_VERSION, FeatureParams

BUNDLE_NAME = "bundle.tar.gz"
LICENCE = "Derived from Jolpica-F1 and OpenF1 data, CC BY-NC-SA 4.0. Non-commercial use only."
STORE_PREFIXES = ("h_", "t_")
RUN_TIMESTAMP_KEY = "built_at"
MEMBER_MODE = 0o644
MEMBER_MTIME = 0

SCHEMA_QUERY = """
SELECT type, name, sql FROM source.sqlite_master
WHERE sql IS NOT NULL AND substr(tbl_name, 1, 2) IN (?, ?)
ORDER BY type DESC, name
"""
CUTOFF_QUERY = """
SELECT season, round, date FROM h_races AS race
WHERE EXISTS (
    SELECT 1 FROM h_entries AS entry
    WHERE entry.season = race.season AND entry.round = race.round AND entry.session = 'race'
)
ORDER BY season DESC, round DESC
LIMIT 1
"""


def utc_now() -> datetime:
    return datetime.now(UTC)


def current_git_sha(environ: Mapping[str, str] = os.environ) -> str:
    if sha := environ.get("GITHUB_SHA"):
        return sha
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=Path(__file__).parent,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def copy_store(source: Path, target: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(source)
    with closing(sqlite3.connect(target, isolation_level=None)) as database:
        database.execute("ATTACH DATABASE ? AS source", (str(source),))
        schema = database.execute(SCHEMA_QUERY, STORE_PREFIXES).fetchall()
        database.execute("BEGIN")
        for kind, name, statement in schema:
            database.execute(statement)
            if kind == "table":
                columns = database.execute(f'PRAGMA source.table_info("{name}")').fetchall()
                order = ", ".join(str(number) for number in range(1, len(columns) + 1))
                database.execute(
                    f'INSERT INTO main."{name}" SELECT * FROM source."{name}" ORDER BY {order}'
                )
        database.execute("DELETE FROM main.h_meta WHERE key = ?", (RUN_TIMESTAMP_KEY,))
        database.execute("COMMIT")
        database.execute("DETACH DATABASE source")
        database.execute("VACUUM")


def data_cutoff(store_path: Path) -> dict:
    with closing(sqlite3.connect(store_path)) as database:
        row = database.execute(CUTOFF_QUERY).fetchone()
    if row is None:
        raise ValueError("the store has no race results")
    season, round_number, day = row
    return {"season": season, "round": round_number, "date": day}


def summarise_metrics(report: dict) -> dict:
    return {
        "backtest": {
            "step": report["step"],
            "test_seasons": report["test_seasons"],
            "objective": report["objective"],
            "models": {mode: data["overall"] for mode, data in report["models"].items()},
            "probabilities": {
                mode: {
                    target: {**data["overall"], "slope": data["slope"]}
                    for target, data in targets.items()
                }
                for mode, targets in report["probabilities"].items()
            },
            "championship": report["championship"]["overall"],
        },
        "gate": report["gate"],
    }


def write_archive(path: Path, members: Mapping[str, Path]) -> None:
    with (
        path.open("wb") as output,
        gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=MEMBER_MTIME) as compressed,
        tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as archive,
    ):
        for name in sorted(members):
            info = tarfile.TarInfo(name)
            info.size = members[name].stat().st_size
            info.mode = MEMBER_MODE
            info.mtime = MEMBER_MTIME
            with members[name].open("rb") as content:
                archive.addfile(info, content)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def export_bundle(
    store_path: Path,
    models_dir: Path,
    report_dir: Path,
    out_dir: Path,
    feature_params: FeatureParams,
    git_sha: str,
    clock: Callable[[], datetime] = utc_now,
) -> dict:
    training = read_json(models_dir / "train.json")
    if training["feature_schema"] != FEATURE_SCHEMA_VERSION:
        raise ValueError("the models were trained with another feature schema")
    calibration = read_json(models_dir / "calibration.json")
    report = read_json(report_dir / "backtest.json")
    models = {name: f"{name}.txt" for name in MODEL_NAMES}
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir) as workspace:
        history = Path(workspace) / HISTORY_NAME
        copy_store(store_path, history)
        members = {HISTORY_NAME: history}
        members |= {file_name: models_dir / file_name for file_name in models.values()}
        manifest = {
            "format": FORMAT,
            "feature_schema": FEATURE_SCHEMA_VERSION,
            "created_at": clock().isoformat(),
            "git_sha": git_sha,
            "data_cutoff": data_cutoff(history),
            "objective": training["objective"],
            "models": models,
            "calibration": {
                "temperature": calibration["temperature"],
                "dnf": calibration["dnf"],
            },
            "points": calibration["points"],
            "feature_params": {
                "era_start_years": list(feature_params.era_start_years),
                "form_half_life_races": feature_params.form_half_life_races,
            },
            "metrics": summarise_metrics(report),
            "files": {name: file_sha256(path) for name, path in members.items()},
            "licence": LICENCE,
        }
        write_manifest(Path(workspace) / MANIFEST_NAME, manifest)
        members[MANIFEST_NAME] = Path(workspace) / MANIFEST_NAME
        archive = out_dir / BUNDLE_NAME
        write_archive(archive, members)
    published = {
        **manifest,
        "bundle_sha256": file_sha256(archive),
        "bundle_bytes": archive.stat().st_size,
    }
    write_manifest(out_dir / MANIFEST_NAME, published)
    return published
