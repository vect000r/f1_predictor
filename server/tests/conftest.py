import pytest

from predictor.db.engine import create_db_engine
from predictor.settings import get_settings


@pytest.fixture
def database_url(tmp_path):
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture(autouse=True)
def isolated_database_url(monkeypatch, database_url):
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def engine(database_url):
    db_engine = create_db_engine(database_url)
    yield db_engine
    db_engine.dispose()
