from pathlib import Path

import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

import predictor.api
from predictor.api.deps import season_year
from predictor.api.schemas.common import (
    ApiModel,
    CircuitRef,
    ConstructorRef,
    DriverRef,
    SessionRef,
)
from predictor.db.models import Base, Season
from predictor.domain import SessionKind
from predictor.main import create_app
from predictor.settings import Settings
from predictor.web import SECURITY_HEADERS

SECRET_TEXT = "secret detail"


class Probe(ApiModel):
    driver: DriverRef
    circuit: CircuitRef
    session: SessionRef
    constructor: ConstructorRef | None = None
    code: str | None


def build_probe_router():
    router = APIRouter()

    @router.get("/boom")
    def boom():
        raise RuntimeError(SECRET_TEXT)

    @router.get("/number/{number}")
    def number(number: int):
        return number

    @router.get("/season/{year}")
    def season(year: int = Depends(season_year)):
        return {"year": year}

    @router.get("/probe", response_model=Probe)
    def probe():
        return Probe(
            driver=DriverRef(id="driver", code=None, given_name="Given", family_name="Family"),
            circuit=CircuitRef(id="circuit", name="Circuit", locality=None, country=None),
            session=SessionRef(kind=SessionKind.RACE, starts_at=None, has_results=False),
            code=None,
        )

    return router


@pytest.fixture
def probe_client(database_url):
    app = create_app(Settings(_env_file=None, database_url=database_url))
    Base.metadata.create_all(app.state.engine)
    app.include_router(build_probe_router(), prefix="/api/probe")
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_unhandled_errors_return_the_generic_body_with_security_headers(probe_client):
    response = probe_client.get("/api/probe/boom")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}
    assert SECRET_TEXT not in response.text
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value


def test_validation_errors_do_not_echo_the_input(probe_client):
    response = probe_client.get("/api/probe/number/not-a-number")

    assert response.status_code == 422
    assert "not-a-number" not in response.text
    assert all(set(error) == {"type", "loc", "msg"} for error in response.json()["detail"])


def test_season_year_rejects_years_below_the_minimum_and_unknown_seasons(probe_client):
    minimum = probe_client.app.state.settings.min_season
    with probe_client.app.state.session_factory() as session:
        session.add_all([Season(year=minimum - 1), Season(year=minimum)])
        session.commit()

    assert probe_client.get(f"/api/probe/season/{minimum}").json() == {"year": minimum}
    for year in (minimum - 1, minimum + 5):
        response = probe_client.get(f"/api/probe/season/{year}")
        assert response.status_code == 404
        assert response.json() == {"detail": "Not Found"}


def test_nullable_fields_are_always_present_in_responses(probe_client):
    body = probe_client.get("/api/probe/probe").json()

    assert body["constructor"] is None
    assert body["code"] is None
    assert body["driver"]["code"] is None
    assert body["circuit"]["locality"] is None
    assert body["circuit"]["country"] is None
    assert body["session"]["starts_at"] is None
    assert set(body) == {"driver", "circuit", "session", "constructor", "code"}


def test_api_source_never_drops_empty_fields():
    api_package = Path(predictor.api.__file__).parent
    forbidden = ("exclude_none", "exclude_unset", "exclude_defaults")

    for source_file in api_package.rglob("*.py"):
        text = source_file.read_text()
        for name in forbidden:
            assert name not in text, f"{name} found in {source_file.name}"
