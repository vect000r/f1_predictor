import hashlib
import io
import zipfile

import httpx
import pytest

from ml.dump_fixture import DUMP_URL, FILE_URL, build_dump, dump_handler
from predictor.ml.dump import (
    DumpError,
    create_dump_client,
    fetch_dump_info,
    obtain_dump,
    read_table,
)


def client_for(handler):
    return create_dump_client("test-agent", 5, httpx.MockTransport(handler))


def test_download_is_verified_and_stored(tmp_path):
    content = build_dump()
    requests = []
    with client_for(dump_handler(content, requests=requests)) as client:
        info = fetch_dump_info(client, DUMP_URL)
        path = obtain_dump(client, info, tmp_path, len(content))

    assert path.read_bytes() == content
    assert info.sha256 == hashlib.sha256(content).hexdigest()
    assert requests == [DUMP_URL, FILE_URL]


def test_redirect_is_followed_with_the_user_agent(tmp_path):
    content = build_dump()
    agents = []

    def handle(request):
        agents.append(request.headers["User-Agent"])
        if str(request.url) == FILE_URL:
            return httpx.Response(302, headers={"Location": "https://files.example/dump.zip"})
        if request.url.host == "files.example":
            return httpx.Response(200, content=content)
        return dump_handler(content)(request)

    with client_for(handle) as client:
        path = obtain_dump(client, fetch_dump_info(client, DUMP_URL), tmp_path, len(content))

    assert path.read_bytes() == content
    assert set(agents) == {"test-agent"}


def test_sha256_mismatch_leaves_no_file(tmp_path):
    with client_for(dump_handler(build_dump(), sha256="0" * 64)) as client:
        info = fetch_dump_info(client, DUMP_URL)
        with pytest.raises(DumpError, match="sha256"):
            obtain_dump(client, info, tmp_path, 1_000_000)

    assert list(tmp_path.iterdir()) == []


def test_size_cap_aborts_and_leaves_no_file(tmp_path):
    content = build_dump()
    with client_for(dump_handler(content)) as client:
        info = fetch_dump_info(client, DUMP_URL)
        with pytest.raises(DumpError, match="larger"):
            obtain_dump(client, info, tmp_path, len(content) - 1)

    assert list(tmp_path.iterdir()) == []


def test_cached_file_with_matching_hash_is_reused(tmp_path):
    content = build_dump()
    requests = []
    with client_for(dump_handler(content, requests=requests)) as client:
        info = fetch_dump_info(client, DUMP_URL)
        first = obtain_dump(client, info, tmp_path, len(content))
        second = obtain_dump(client, info, tmp_path, len(content))
        first.write_bytes(b"damaged")
        third = obtain_dump(client, info, tmp_path, len(content))

    assert first == second == third
    assert third.read_bytes() == content
    assert requests.count(FILE_URL) == 2


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"delayed_dumps": {"csv": None}},
        {
            "delayed_dumps": {
                "csv": {
                    "file_hash": "../escape",
                    "uploaded_at": "2030-01-01T00:00:00Z",
                    "download_url": FILE_URL,
                }
            }
        },
    ],
)
def test_bad_metadata_is_rejected(payload):
    with (
        client_for(lambda request: httpx.Response(200, json=payload)) as client,
        pytest.raises(DumpError),
    ):
        fetch_dump_info(client, DUMP_URL)


def test_tables_are_read_by_column_name():
    with zipfile.ZipFile(io.BytesIO(build_dump(shuffle=True))) as archive:
        rows = list(read_table(archive, "team", ("id", "name", "reference")))

    assert (rows[0]["id"], rows[0]["name"], rows[0]["reference"]) == ("1", "Team", "team")


@pytest.mark.parametrize(("table", "columns"), [("nothing", ("id",)), ("team", ("colour",))])
def test_missing_table_or_column_is_an_error(table, columns):
    with zipfile.ZipFile(io.BytesIO(build_dump())) as archive, pytest.raises(DumpError):
        list(read_table(archive, table, columns))
