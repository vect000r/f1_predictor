import pytest
from fastapi.testclient import TestClient

from predictor.db.engine import create_db_engine, make_session_factory
from predictor.db.models import Base
from predictor.main import create_app
from predictor.settings import Settings, get_settings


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


@pytest.fixture
def client(database_url):
    app = create_app(Settings(_env_file=None, database_url=database_url))
    Base.metadata.create_all(app.state.engine)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db(client):
    session = client.app.state.session_factory()
    yield session
    session.rollback()
    session.close()
