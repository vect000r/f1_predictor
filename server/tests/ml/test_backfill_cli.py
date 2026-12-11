import re
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import create_engine, select

from ml.dump_fixture import build_dump, dump_handler
from predictor.ml import __main__ as cli
from predictor.ml import backfill, store
from predictor.settings import Settings


def serve(monkeypatch, handler):
    transport = httpx.MockTransport(handler)

    def run(settings, store_path, dump_cache, with_topup):
        return backfill.run_backfill(
            settings,
            store_path,
            dump_cache,
            with_topup,
            transport=transport,
            clock=lambda: datetime(2030, 4, 1, tzinfo=UTC),
        )

    monkeypatch.setattr(cli, "run_backfill", run)


def read_meta(path):
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        values = dict(connection.execute(select(store.meta)).all())
    engine.dispose()
    return values


def test_backfill_prints_a_summary(tmp_path, monkeypatch, capsys):
    serve(monkeypatch, dump_handler(build_dump()))
    path = tmp_path / "var" / "history.sqlite"

    code = cli.main(["backfill", "--store", str(path), "--no-topup"], settings=Settings())

    assert code == 0
    assert re.fullmatch(
        r"seasons=1 races=1 entries=5 skipped=0 dump_sha256=[0-9a-f]{12}\n",
        capsys.readouterr().out,
    )
    meta = read_meta(path)
    assert set(meta) == {"dump_sha256", "dump_uploaded_at", "built_at"}
    assert [item.name for item in path.parent.iterdir()] == ["history.sqlite"]


def test_backfill_tops_up_from_the_api_and_keeps_the_dump(tmp_path, monkeypatch, capsys):
    requests = []
    dump = dump_handler(build_dump(), requests=requests)

    def handle(request):
        if request.url.path.startswith("/ergast/"):
            requests.append(str(request.url))
            payload = {"limit": "100", "offset": "0", "total": "0", "RaceTable": {"Races": []}}
            return httpx.Response(200, json={"MRData": payload})
        return dump(request)

    serve(monkeypatch, handle)
    path = tmp_path / "history.sqlite"
    cache = tmp_path / "cache"

    code = cli.main(
        ["backfill", "--store", str(path), "--dump-cache", str(cache)], settings=Settings()
    )

    assert code == 0
    assert any("/ergast/f1/2030/races/" in url for url in requests)
    assert not any("latest" in url for url in requests)
    assert read_meta(path)["api_topup_until"] == ""
    assert len(list(cache.glob("*.zip"))) == 1


@pytest.mark.parametrize(
    ("handler", "error"),
    [
        (dump_handler(build_dump(), sha256="0" * 64), "DumpError"),
        (lambda request: httpx.Response(500), "HTTPStatusError"),
    ],
)
def test_failure_prints_the_error_type_and_keeps_the_old_store(
    tmp_path, monkeypatch, capsys, handler, error
):
    serve(monkeypatch, handler)
    path = tmp_path / "history.sqlite"
    path.write_bytes(b"previous")

    code = cli.main(["backfill", "--store", str(path), "--no-topup"], settings=Settings())

    assert code == 1
    assert capsys.readouterr().out == f"backfill failed: {error}\n"
    assert path.read_bytes() == b"previous"
    assert [item.name for item in tmp_path.iterdir() if item.suffix != ".db"] == ["history.sqlite"]
