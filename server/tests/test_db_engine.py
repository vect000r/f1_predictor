from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import Column, DateTime, ForeignKey, Integer, MetaData, Table, select, text
from sqlalchemy.exc import IntegrityError

from predictor.db.engine import create_db_engine, make_session_factory, sqlite_file_path
from predictor.db.types import UtcDateTime

metadata = MetaData()
parents = Table("parents", metadata, Column("id", Integer, primary_key=True))
children = Table(
    "children",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("parent_id", ForeignKey("parents.id")),
    Column("moment", UtcDateTime),
    Column("raw_moment", DateTime),
)


@pytest.fixture
def schema(engine):
    metadata.create_all(engine)


def test_wal_journal_mode_is_enabled(engine):
    with engine.connect() as connection:
        assert connection.execute(text("pragma journal_mode")).scalar_one() == "wal"


def test_in_memory_database_skips_wal():
    engine = create_db_engine("sqlite:///:memory:")

    with engine.connect() as connection:
        assert connection.execute(text("pragma journal_mode")).scalar_one() == "memory"
    engine.dispose()


def test_pragmas_are_applied(engine):
    with engine.connect() as connection:
        assert connection.execute(text("pragma foreign_keys")).scalar_one() == 1
        assert connection.execute(text("pragma busy_timeout")).scalar_one() == 5000


def test_missing_parent_directory_is_created(tmp_path):
    database_path = tmp_path / "nested" / "deeper" / "app.db"

    engine = create_db_engine(f"sqlite:///{database_path}")
    engine.connect().close()

    assert database_path.exists()
    engine.dispose()


def test_sqlite_file_path_ignores_memory_urls():
    assert sqlite_file_path("sqlite:///:memory:") is None
    assert sqlite_file_path("sqlite://") is None
    assert str(sqlite_file_path("sqlite:///./var/app.db")) == "var/app.db"


def test_foreign_keys_are_enforced(engine, schema):
    with engine.begin() as connection, pytest.raises(IntegrityError):
        connection.execute(children.insert().values(id=1, parent_id=99))


def test_session_factory_keeps_objects_loaded_after_commit(engine, schema):
    session = make_session_factory(engine)()
    session.execute(parents.insert().values(id=1))
    session.commit()

    assert session.execute(select(parents)).one().id == 1
    assert session.expire_on_commit is False
    session.close()


def test_aware_datetime_round_trips_as_utc(engine, schema):
    local = datetime(2026, 3, 15, 7, 0, tzinfo=timezone(timedelta(hours=2)))
    with engine.begin() as connection:
        connection.execute(children.insert().values(id=1, moment=local, raw_moment=local))

    with engine.connect() as connection:
        row = connection.execute(select(children)).one()

    assert row.moment == datetime(2026, 3, 15, 5, 0, tzinfo=UTC)
    assert row.moment.utcoffset() == timedelta(0)
    assert row.raw_moment == datetime(2026, 3, 15, 7, 0)


def test_naive_datetime_is_rejected():
    with pytest.raises(ValueError):
        UtcDateTime().process_bind_param(datetime(2026, 3, 15, 5, 0), None)


def test_none_passes_through():
    column_type = UtcDateTime()

    assert column_type.process_bind_param(None, None) is None
    assert column_type.process_result_value(None, None) is None
