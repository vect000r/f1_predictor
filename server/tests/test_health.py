from fastapi.testclient import TestClient

from predictor.main import create_app
from predictor.settings import Settings


def make_client() -> TestClient:
    return TestClient(create_app(Settings(_env_file=None)))


def test_healthz_returns_ok():
    response = make_client().get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_healthz_rejects_post():
    assert make_client().post("/healthz").status_code == 405


def test_openapi_is_served_under_api():
    assert make_client().get("/api/openapi.json").status_code == 200


def test_interactive_docs_are_disabled():
    client = make_client()

    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


def test_settings_are_stored_on_app_state():
    settings = Settings(_env_file=None, min_season=2030)

    assert create_app(settings).state.settings is settings


def test_app_exposes_a_session_factory(tmp_path):
    settings = Settings(_env_file=None, database_url=f"sqlite:///{tmp_path}/app.db")

    session_factory = create_app(settings).state.session_factory

    with session_factory() as session:
        assert session.connection().exec_driver_sql("select 1").scalar() == 1
