import hashlib
import io
import json
import sqlite3
import tarfile
from functools import cache

import lightgbm
import numpy as np

from predictor.model.bundle import HISTORY_NAME, MANIFEST_NAME, MODEL_NAMES
from predictor.model.features import FEATURE_SCHEMA_VERSION


@cache
def tiny_model_text() -> str:
    generator = np.random.default_rng(0)
    features = generator.random((60, 3))
    data = lightgbm.Dataset(features, label=features[:, 0])
    parameters = {"objective": "regression", "min_data_in_leaf": 5, "verbose": -1}
    return lightgbm.train(parameters, data, num_boost_round=3).model_to_string()


@cache
def history_bytes() -> bytes:
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE race (round INTEGER)")
    connection.execute("INSERT INTO race VALUES (1)")
    connection.commit()
    content = connection.serialize()
    connection.close()
    return content


def bundle_files(**overrides: bytes) -> dict[str, bytes]:
    files = {f"{name}.txt": tiny_model_text().encode() for name in MODEL_NAMES}
    files[HISTORY_NAME] = history_bytes()
    return {**files, **overrides}


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def manifest_data(contents: dict[str, bytes], /, **overrides) -> dict:
    data = {
        "format": 1,
        "feature_schema": FEATURE_SCHEMA_VERSION,
        "created_at": "2030-03-04T05:06:07+00:00",
        "git_sha": "abc123",
        "data_cutoff": {"season": 2029, "round": 22, "date": "2029-12-01"},
        "objective": "lambdarank",
        "models": {name: f"{name}.txt" for name in MODEL_NAMES},
        "calibration": {},
        "points": {},
        "feature_params": {},
        "metrics": {},
        "files": {name: sha256(content) for name, content in contents.items()},
        "licence": "CC BY-NC-SA 4.0",
    }
    return {**data, **overrides}


def tar_bytes(entries: list[tuple[tarfile.TarInfo, bytes]]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for info, content in entries:
            archive.addfile(info, io.BytesIO(content) if info.isreg() else None)
    return buffer.getvalue()


def file_entry(name: str, content: bytes) -> tuple[tarfile.TarInfo, bytes]:
    info = tarfile.TarInfo(name)
    info.size = len(content)
    return info, content


def build_bundle(contents=None, /, extra_entries=(), **overrides) -> tuple[bytes, dict]:
    contents = bundle_files() if contents is None else contents
    manifest = manifest_data(contents, **overrides)
    contents = {**contents, MANIFEST_NAME: json.dumps(manifest).encode()}
    entries = [file_entry(name, content) for name, content in contents.items()]
    archive = tar_bytes([*entries, *extra_entries])
    return archive, {**manifest, "bundle_sha256": sha256(archive), "bundle_bytes": len(archive)}


def write_bundle(directory, contents=None, /, **overrides) -> None:
    contents = bundle_files() if contents is None else contents
    directory.mkdir(parents=True)
    for name, content in contents.items():
        (directory / name).write_bytes(content)
    manifest = manifest_data(contents, **overrides)
    (directory / MANIFEST_NAME).write_text(json.dumps(manifest))
