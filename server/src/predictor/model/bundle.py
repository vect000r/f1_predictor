import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

from predictor.model.features import FEATURE_SCHEMA_VERSION

FORMAT = 1
MANIFEST_NAME = "manifest.json"
HISTORY_NAME = "history.sqlite"
MODEL_NAMES = ("race_pre", "race_post", "quali", "dnf")
OBJECTIVES = ("lambdarank", "rank_xendcg")
SAFE_FILE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,127}")


class BundleError(Exception):
    pass


@dataclass(frozen=True)
class DataCutoff:
    season: int
    round: int
    date: date


@dataclass(frozen=True)
class Manifest:
    format: int
    feature_schema: int
    created_at: datetime
    git_sha: str
    data_cutoff: DataCutoff
    objective: str
    models: Mapping[str, str]
    calibration: Mapping[str, Any]
    points: Mapping[str, Any]
    feature_params: Mapping[str, Any]
    metrics: Mapping[str, Any]
    files: Mapping[str, str]
    licence: str


def is_compatible(data: object) -> bool:
    return (
        isinstance(data, Mapping)
        and data.get("format") == FORMAT
        and data.get("feature_schema") == FEATURE_SCHEMA_VERSION
    )


def is_safe_file_name(name: str) -> bool:
    return SAFE_FILE_NAME.fullmatch(name) is not None and ".." not in name


def _require(data: Mapping[str, Any], key: str, kind: type) -> Any:
    value = data.get(key)
    if not isinstance(value, kind) or isinstance(value, bool):
        raise BundleError(f"manifest field {key} is missing or has the wrong type")
    return value


def _mapping(data: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    return MappingProxyType(dict(_require(data, key, dict)))


def _data_cutoff(data: Mapping[str, Any]) -> DataCutoff:
    cutoff = _require(data, "data_cutoff", dict)
    try:
        day = date.fromisoformat(_require(cutoff, "date", str))
    except ValueError:
        raise BundleError("manifest data_cutoff date is invalid") from None
    return DataCutoff(_require(cutoff, "season", int), _require(cutoff, "round", int), day)


def _created_at(data: Mapping[str, Any]) -> datetime:
    try:
        created_at = datetime.fromisoformat(_require(data, "created_at", str))
    except ValueError:
        raise BundleError("manifest created_at is invalid") from None
    if created_at.utcoffset() is None:
        raise BundleError("manifest created_at needs a timezone")
    return created_at


def _files(data: Mapping[str, Any]) -> Mapping[str, str]:
    files = _mapping(data, "files")
    for name, digest in files.items():
        if not is_safe_file_name(name) or name == MANIFEST_NAME or not isinstance(digest, str):
            raise BundleError("manifest lists an unsafe file entry")
    if HISTORY_NAME not in files:
        raise BundleError("manifest does not list the history store")
    return files


def _models(data: Mapping[str, Any], files: Mapping[str, str]) -> Mapping[str, str]:
    models = _mapping(data, "models")
    for name in MODEL_NAMES:
        if _require(models, name, str) not in files:
            raise BundleError(f"manifest model {name} is not a listed file")
    return MappingProxyType({name: models[name] for name in MODEL_NAMES})


def validate_manifest(data: object) -> Manifest:
    if not is_compatible(data):
        raise BundleError("manifest format or feature schema is not supported")
    files = _files(data)
    objective = _require(data, "objective", str)
    if objective not in OBJECTIVES:
        raise BundleError("manifest objective is unknown")
    return Manifest(
        format=data["format"],
        feature_schema=data["feature_schema"],
        created_at=_created_at(data),
        git_sha=_require(data, "git_sha", str),
        data_cutoff=_data_cutoff(data),
        objective=objective,
        models=_models(data, files),
        calibration=_mapping(data, "calibration"),
        points=_mapping(data, "points"),
        feature_params=_mapping(data, "feature_params"),
        metrics=_mapping(data, "metrics"),
        files=files,
        licence=_require(data, "licence", str),
    )


def read_manifest(path: Path) -> Manifest:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise BundleError("manifest cannot be read") from None
    return validate_manifest(data)


def write_manifest(path: Path, data: Mapping[str, Any]) -> Manifest:
    manifest = validate_manifest(data)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
