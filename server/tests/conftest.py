import pytest
from sqlalchemy.orm import Session

from predictor.db.engine import create_db_engine, make_session_factory


@pytest.fixture(autouse=True)
def isolated_database_url(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/app.db")


@pytest.fixture
def engine(tmp_path):
    db_engine = create_db_engine(f"sqlite:///{tmp_path}/test.db")
    yield db_engine
    db_engine.dispose()


@pytest.fixture
def db_session(engine):
    session: Session = make_session_factory(engine)()
    yield session
    session.rollback()
    session.close()
