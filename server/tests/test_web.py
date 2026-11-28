import logging

import pytest
from fastapi.testclient import TestClient

from predictor.main import create_app
from predictor.settings import Settings
from predictor.web import IMMUTABLE_CACHE_CONTROL, SECURITY_HEADERS

INDEX_HTML = "<html><body>spa</body></html>"
ASSET_JS = "console.log('asset');" * 100


@pytest.fixture
def static_dir(tmp_path):
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text(INDEX_HTML)
    (root / "assets" / "app.js").write_text(ASSET_JS)
    (root / "favicon.svg").write_text("<svg></svg>")
    (tmp_path / "secret.txt").write_text("outside-the-static-dir")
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

    assert "outside-the-static-dir" not in response.text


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
