import pytest

from predictor.db.engine import create_db_engine, make_session_factory
from predictor.db.models import Base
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


@pytest.fixture
def db_session(engine):
    Base.metadata.create_all(engine)
    session = make_session_factory(engine)()
    yield session
    session.rollback()
    session.close()
