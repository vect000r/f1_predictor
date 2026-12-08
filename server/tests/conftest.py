import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from predictor.api.deps import get_db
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
def connection(engine):
    @event.listens_for(engine, "connect")
    def disable_implicit_begin(dbapi_connection, connection_record):
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def begin_explicitly(connection_for_begin):
        connection_for_begin.exec_driver_sql("BEGIN")

    Base.metadata.create_all(engine)
    with engine.connect() as test_connection:
        outer_transaction = test_connection.begin()
        yield test_connection
        outer_transaction.rollback()


@pytest.fixture
def db(connection):
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()


@pytest.fixture
def client(db, database_url):
    app = create_app(Settings(_env_file=None, database_url=database_url, sync_enabled=False))

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
