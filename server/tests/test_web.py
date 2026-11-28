import asyncio
import logging
from urllib.parse import unquote

import pytest
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from predictor.main import create_app
from predictor.settings import Settings
from predictor.web import IMMUTABLE_CACHE_CONTROL, SECURITY_HEADERS, find_static_file

SECRET_MARKER = "outside-the-static-dir"
INDEX_HTML = "<html><body>spa</body></html>"
ASSET_JS = "console.log('asset');" * 100


@pytest.fixture
def static_dir(tmp_path):
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text(INDEX_HTML)
    (root / "assets" / "app.js").write_text(ASSET_JS)
    (root / "favicon.svg").write_text("<svg></svg>")
    (tmp_path / "secret.txt").write_text(SECRET_MARKER)
    (root / "link.txt").symlink_to(tmp_path / "secret.txt")
    return root


@pytest.fixture
def client(static_dir):
    return TestClient(create_app(Settings(_env_file=None, static_dir=static_dir)))


def test_root_and_deep_links_return_index_without_caching(client):
    for path in ("/", "/standings/deep/link"):
        response = client.get(path)

        assert response.status_code == 200
        assert response.text == INDEX_HTML
        assert response.headers["cache-control"] == "no-cache"


def test_assets_are_served_as_immutable(client):
    response = client.get("/assets/app.js")

    assert response.status_code == 200
    assert response.text == ASSET_JS
    assert response.headers["cache-control"] == IMMUTABLE_CACHE_CONTROL


def test_top_level_files_are_served(client):
    response = client.get("/favicon.svg")

    assert response.status_code == 200
    assert response.text == "<svg></svg>"


def test_api_paths_never_fall_back_to_index(client):
    for path in ("/api", "/api/unknown", "/api/unknown/deeper"):
        response = client.get(path)

        assert response.status_code == 404
        assert response.json() == {"detail": "Not Found"}


def test_existing_routes_win_over_the_catch_all(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/api/openapi.json").status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/..%2F..%2Fsecret.txt",
        "/%2e%2e/%2e%2e/secret.txt",
        "/../secret.txt",
        "/assets/../../secret.txt",
    ],
)
def test_path_traversal_never_returns_outside_files(client, path):
    response = client.get(path)

    assert SECRET_MARKER not in response.text


def test_security_headers_are_on_json_and_html_responses(client):
    for path in ("/healthz", "/", "/api/unknown", "/assets/app.js"):
        response = client.get(path)

        for name, value in SECURITY_HEADERS.items():
            assert response.headers[name] == value


def test_large_responses_are_gzipped(client):
    response = client.get("/assets/app.js", headers={"Accept-Encoding": "gzip"})

    assert response.headers["content-encoding"] == "gzip"
    assert response.text == ASSET_JS


def test_catch_all_is_the_last_route_and_read_only(client):
    last_route = client.app.routes[-1]

    assert last_route.path == "/{path:path}"
    assert last_route.methods == {"GET", "HEAD"}
    assert client.post("/").status_code == 405
    assert client.delete("/standings").status_code == 405


def test_head_is_allowed(client):
    assert client.head("/").status_code == 200


def test_without_static_dir_nothing_is_served():
    client = TestClient(create_app(Settings(_env_file=None, static_dir=None)))

    assert client.get("/").status_code == 404
    assert client.get("/healthz").status_code == 200


def test_empty_static_dir_setting_does_not_serve_the_working_directory(monkeypatch):
    monkeypatch.setenv("STATIC_DIR", "")
    client = TestClient(create_app(Settings(_env_file=None)))

    assert client.get("/").status_code == 404
    assert client.get("/pyproject.toml").status_code == 404


def test_missing_index_logs_a_warning_and_serves_nothing(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        client = TestClient(create_app(Settings(_env_file=None, static_dir=tmp_path)))

    assert client.get("/").status_code == 404
    assert client.get("/healthz").status_code == 200
    assert caplog.text.count("Frontend not served") == 1


def call_asgi(app, raw_path):
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": unquote(raw_path),
        "raw_path": raw_path.encode(),
        "query_string": b"",
        "headers": [],
        "server": ("testserver", 80),
        "client": ("testclient", 50000),
    }
    messages = []

    async def run():
        body_sent = False
        never_set = asyncio.Event()

        async def receive():
            nonlocal body_sent
            if body_sent:
                await never_set.wait()
            body_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        await app(scope, receive, send)

    asyncio.run(run())
    start = next(message for message in messages if message["type"] == "http.response.start")
    headers = {name.decode().lower(): value.decode() for name, value in start["headers"]}
    return start["status"], headers


@pytest.mark.parametrize("raw_path", ["/a%00b", "/" + "x" * 5000, "/" + "x" * 5000 + "/y"])
def test_odd_paths_never_crash_and_keep_security_headers(static_dir, raw_path):
    app = create_app(Settings(_env_file=None, static_dir=static_dir))

    status, headers = call_asgi(app, raw_path)

    assert status in (200, 404)
    for name, value in SECURITY_HEADERS.items():
        assert headers[name.lower()] == value


@pytest.mark.parametrize(
    "path",
    ["../secret.txt", "..%2fsecret.txt", "assets/../../secret.txt", "/etc/passwd", "link.txt"],
)
def test_find_static_file_rejects_escapes(static_dir, path):
    assert find_static_file(static_dir.resolve(), path) is None


@pytest.mark.parametrize("path", ["a\x00b", "x" * 5000, "assets", ""])
def test_find_static_file_treats_odd_input_as_not_a_file(static_dir, path):
    assert find_static_file(static_dir.resolve(), path) is None


def test_find_static_file_returns_existing_files(static_dir):
    root = static_dir.resolve()

    assert find_static_file(root, "favicon.svg") == root / "favicon.svg"


@pytest.fixture
def failing_app():
    app = create_app(Settings(_env_file=None, static_dir=None))

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret detail")

    @app.get("/stream")
    def stream():
        def chunks():
            yield b"first"
            raise RuntimeError("mid-stream")

        return StreamingResponse(chunks())

    return app


def test_unhandled_errors_return_generic_json_with_security_headers(failing_app, caplog):
    with caplog.at_level(logging.ERROR):
        response = TestClient(failing_app).get("/boom")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}
    assert "secret detail" not in response.text
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value
    assert caplog.text.count("unhandled error") == 1


def test_errors_after_the_response_started_are_re_raised(failing_app):
    with pytest.raises(RuntimeError, match="mid-stream"):
        TestClient(failing_app).get("/stream")


def test_hsts_is_set_on_json_and_html_responses(client):
    for path in ("/healthz", "/"):
        assert client.get(path).headers["strict-transport-security"] == "max-age=31536000"


def test_index_html_path_is_not_cached(client):
    response = client.get("/index.html")

    assert response.text == INDEX_HTML
    assert response.headers["cache-control"] == "no-cache"


def test_missing_assets_directory_warns_and_still_serves_index(tmp_path, caplog):
    (tmp_path / "index.html").write_text(INDEX_HTML)

    with caplog.at_level(logging.WARNING):
        client = TestClient(create_app(Settings(_env_file=None, static_dir=tmp_path)))

    assert client.get("/").text == INDEX_HTML
    assert caplog.text.count("Frontend assets not served") == 1
