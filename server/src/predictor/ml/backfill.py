import shutil
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from predictor.ml import store, telemetry_store
from predictor.ml.dump import create_dump_client, fetch_dump_info, obtain_dump
from predictor.ml.dump_load import load_dump
from predictor.ml.telemetry_backfill import TelemetryReport, run_telemetry_backfill
from predictor.ml.topup import top_up
from predictor.settings import Settings
from predictor.sources.jolpica import create_jolpica_client


@dataclass(frozen=True)
class BackfillReport:
    seasons: int
    races: int
    entries: int
    skipped: int
    dump_sha256: str


def utc_now() -> datetime:
    return datetime.now(UTC)


def run_backfill(
    settings: Settings,
    store_path: Path,
    dump_cache: Path | None = None,
    with_topup: bool = True,
    transport: httpx.BaseTransport | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> BackfillReport:
    store_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store_path.parent) as workspace:
        client = create_dump_client(settings.user_agent, settings.http_timeout_seconds, transport)
        with client:
            info = fetch_dump_info(client, settings.jolpica_dump_url)
            archive_path = obtain_dump(
                client, info, dump_cache or Path(workspace), settings.ml_dump_max_bytes
            )
        building = Path(workspace) / "history.sqlite"
        engine = store.create_store(building)
        try:
            with engine.begin() as connection, zipfile.ZipFile(archive_path) as archive:
                skipped = load_dump(archive, connection, settings.ml_history_start)
            meta = {
                "dump_sha256": info.sha256,
                "dump_uploaded_at": info.uploaded_at.isoformat(),
            }
            now = clock()
            if with_topup:
                jolpica = create_jolpica_client(settings, transport)
                try:
                    with engine.begin() as connection:
                        until = top_up(jolpica, connection, info.uploaded_at.date(), now.date())
                finally:
                    jolpica.close()
                meta["api_topup_until"] = until.isoformat() if until else ""
            meta["built_at"] = now.isoformat()
            with engine.begin() as connection:
                store.write_meta(connection, meta)
                seasons, races, entries = store.count_history(connection)
        finally:
            engine.dispose()
        building.replace(store_path)
    return BackfillReport(seasons, races, entries, skipped, info.sha256)


def run_backfill_with_telemetry(
    settings: Settings,
    store_path: Path,
    build: Callable[[], BackfillReport],
    telemetry: Callable[[Settings, Path], TelemetryReport] = run_telemetry_backfill,
) -> tuple[BackfillReport, TelemetryReport]:
    store_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store_path.parent) as workspace:
        previous = Path(workspace) / "previous.sqlite"
        if store_path.is_file():
            shutil.copyfile(store_path, previous)
        report = build()
        if previous.is_file():
            telemetry_store.carry_over(previous, store_path)
    return report, telemetry(settings, store_path)
