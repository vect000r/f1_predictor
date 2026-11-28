import pytest
from fastapi import APIRouter, HTTPException

from predictor.api.deps import DbSession
from predictor.db.models import Season

SEASON_YEAR = 2031


@pytest.fixture(scope="module")
def shared_database_url(tmp_path_factory):
    return f"sqlite:///{tmp_path_factory.mktemp('shared') / 'shared.db'}"


@pytest.fixture
def database_url(shared_database_url):
    return shared_database_url


def build_router():
    router = APIRouter()

    @router.get("/season/{year}")
    def read_season(year: int, db: DbSession):
        season = db.get(Season, year)
        if season is None:
            raise HTTPException(status_code=404, detail="Not Found")
        return {"year": season.year}

    return router


@pytest.fixture
def pattern_client(client):
    client.app.include_router(build_router(), prefix="/api/pattern")
    return client


def test_a_flushed_row_is_visible_through_the_client(pattern_client, db):
    db.add(Season(year=SEASON_YEAR))
    db.flush()

    response = pattern_client.get(f"/api/pattern/season/{SEASON_YEAR}")

    assert response.status_code == 200
    assert response.json() == {"year": SEASON_YEAR}


def test_the_next_test_sees_no_rows_left_behind(pattern_client):
    assert pattern_client.get(f"/api/pattern/season/{SEASON_YEAR}").status_code == 404


def test_a_commit_inside_a_test_is_rolled_back_too(pattern_client, db):
    db.add(Season(year=SEASON_YEAR))
    db.commit()

    assert pattern_client.get(f"/api/pattern/season/{SEASON_YEAR}").status_code == 200


def test_after_a_commit_the_next_test_still_sees_no_rows(pattern_client):
    assert pattern_client.get(f"/api/pattern/season/{SEASON_YEAR}").status_code == 404
