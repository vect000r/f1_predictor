import pytest
from fastapi import APIRouter, HTTPException

from predictor.api.deps import DbSession
from predictor.db.models import Season

FLUSHED_YEAR = 2031
COMMITTED_YEAR = 2032


@pytest.fixture(scope="module")
def shared_database_url(tmp_path_factory):
    return f"sqlite:///{tmp_path_factory.mktemp('shared') / 'shared.db'}"


@pytest.fixture
def database_url(shared_database_url):
    return shared_database_url


@pytest.fixture
def pattern_client(client):
    router = APIRouter()

    @router.get("/season/{year}")
    def read_season(year: int, db: DbSession):
        season = db.get(Season, year)
        if season is None:
            raise HTTPException(status_code=404, detail="Not Found")
        return {"year": season.year}

    client.app.include_router(router, prefix="/api/pattern")
    return client


def test_a_flushed_row_is_visible_through_the_client(pattern_client, db):
    db.add(Season(year=FLUSHED_YEAR))
    db.flush()

    response = pattern_client.get(f"/api/pattern/season/{FLUSHED_YEAR}")

    assert response.status_code == 200
    assert response.json() == {"year": FLUSHED_YEAR}


def test_a_committed_row_is_visible_through_the_client(pattern_client, db):
    db.add(Season(year=COMMITTED_YEAR))
    db.commit()

    assert pattern_client.get(f"/api/pattern/season/{COMMITTED_YEAR}").status_code == 200


def test_later_tests_see_no_rows_left_behind(pattern_client):
    for year in (FLUSHED_YEAR, COMMITTED_YEAR):
        assert pattern_client.get(f"/api/pattern/season/{year}").status_code == 404
