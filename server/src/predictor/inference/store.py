import json
import logging
import os
import re
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from urllib.parse import quote

import lightgbm

from predictor.model.bundle import (
    HISTORY_NAME,
    MANIFEST_NAME,
    BundleError,
    Manifest,
    read_manifest,
)

logger = logging.getLogger(__name__)

POINTER_NAME = "current.json"
TITLE_ODDS_DIR = "title_odds"
TAG_PATTERN = re.compile(r"model-[A-Za-z0-9._-]{1,100}")


@dataclass(frozen=True)
class LoadedModel:
    tag: str
    manifest: Manifest
    boosters: Mapping[str, lightgbm.Booster]
    history_path: Path

    @property
    def history_url(self) -> str:
        sqlite_path = quote(str(self.history_path.resolve()))
        return f"sqlite:///file:{quote(sqlite_path)}?mode=ro&uri=true"


def load_bundle(directory: Path, tag: str) -> LoadedModel:
    manifest = read_manifest(directory / MANIFEST_NAME)
    history_path = directory / HISTORY_NAME
    if not history_path.is_file():
        raise BundleError("bundle has no history store")
    boosters = {
        name: lightgbm.Booster(model_file=str(directory / file_name))
        for name, file_name in manifest.models.items()
    }
    return LoadedModel(tag, manifest, MappingProxyType(boosters), history_path)


def read_pointer_tag(model_dir: Path) -> str | None:
    try:
        pointer = json.loads((model_dir / POINTER_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    tag = pointer.get("tag") if isinstance(pointer, dict) else None
    if not isinstance(tag, str) or TAG_PATTERN.fullmatch(tag) is None:
        return None
    return tag


def write_pointer(model_dir: Path, tag: str) -> None:
    staged = model_dir / f".{POINTER_NAME}.tmp"
    staged.write_text(json.dumps({"tag": tag, "path": tag}), encoding="utf-8")
    os.replace(staged, model_dir / POINTER_NAME)


def load_current(model_dir: Path) -> LoadedModel:
    tag = read_pointer_tag(model_dir)
    if tag is None:
        raise BundleError("model pointer is invalid")
    return load_bundle(model_dir / tag, tag)


class ModelStore:
    def __init__(self, model_dir: Path) -> None:
        self._model_dir = model_dir
        self._lock = threading.Lock()
        self._model: LoadedModel | None = None
        self._seen_pointer: tuple[int, int, int] | None = None

    @property
    def title_odds_dir(self) -> Path:
        return self._model_dir / TITLE_ODDS_DIR

    def current(self) -> LoadedModel | None:
        with self._lock:
            pointer = self._pointer_signature()
            if pointer != self._seen_pointer:
                self._seen_pointer = pointer
                self._reload(pointer is not None)
            return self._model

    def _pointer_signature(self) -> tuple[int, int, int] | None:
        try:
            stat = (self._model_dir / POINTER_NAME).stat()
        except OSError:
            return None
        return (stat.st_ino, stat.st_mtime_ns, stat.st_size)

    def _reload(self, has_pointer: bool) -> None:
        if not has_pointer:
            self._model = None
            return
        try:
            self._model = load_current(self._model_dir)
        except Exception as error:
            logger.warning("model bundle not loaded: %s", type(error).__name__)
