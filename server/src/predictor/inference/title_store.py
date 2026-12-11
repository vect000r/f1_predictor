import hashlib
import json
import logging
import os
import shutil
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from predictor.model.championship_sim import ChampionshipForecast, Outlook

logger = logging.getLogger(__name__)

SIMULATION_VERSION = 1


def digest_of(inputs: object) -> str:
    return hashlib.sha256(repr((SIMULATION_VERSION, inputs)).encode()).hexdigest()


def parse_outlooks(rows: Mapping[str, Any]) -> dict[str, Outlook]:
    return {name: Outlook(**values) for name, values in rows.items()}


class TitleStore:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def get_or_compute(
        self, tag: str, inputs: object, compute: Callable[[], ChampionshipForecast]
    ) -> ChampionshipForecast:
        path = self._directory / tag / f"{digest_of(inputs)}.json"
        stored = self._read(path)
        if stored is not None:
            return stored
        forecast = compute()
        self._write(path, forecast)
        return forecast

    def _read(self, path: Path) -> ChampionshipForecast | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return ChampionshipForecast(
                parse_outlooks(data["drivers"]), parse_outlooks(data["constructors"])
            )
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            logger.warning("stored title odds ignored: %s", type(error).__name__)
            return None

    def _write(self, path: Path, forecast: ChampionshipForecast) -> None:
        try:
            if not path.parent.is_dir():
                shutil.rmtree(self._directory, ignore_errors=True)
                path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=path.parent, delete=False
            ) as staged:
                json.dump(asdict(forecast), staged)
            os.replace(staged.name, path)
        except OSError as error:
            logger.warning("title odds not stored: %s", type(error).__name__)
