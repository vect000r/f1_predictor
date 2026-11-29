import datetime as dt
from dataclasses import replace

import pytest
from sqlalchemy import select

from predictor.db.models import Circuit, Constructor, Driver, Race, Season
from predictor.ingest.common import (
    IngestResult,
    set_if_changed,
    upsert_by_id,
    upsert_by_unique,
    upsert_constructor,
    upsert_driver,
)
from predictor.sources.jolpica import JolpicaConstructor, JolpicaDriver

DRIVER = JolpicaDriver("test_driver", "TST", 7, "Tessa", "Driver", "Testish")
CONSTRUCTOR = JolpicaConstructor("test_team", "Test Team", "Testish")


def test_set_if_changed_reports_a_change_only_when_a_value_differs():
    driver = Driver(id="d", given_name="A", family_name="B", code=None)

    assert set_if_changed(driver, {"given_name": "A", "code": None}) is False
    assert set_if_changed(driver, {"given_name": "A", "code": "ABC"}) is True
    assert (driver.given_name, driver.code) == ("A", "ABC")
    assert set_if_changed(driver, {"code": None}) is True
    assert driver.code is None


def test_upsert_driver_inserts_then_ignores_an_equal_rerun(db_session):
    assert upsert_driver(db_session, DRIVER) == IngestResult(1)
    assert upsert_driver(db_session, DRIVER) == IngestResult(0)

    stored = db_session.get(Driver, "test_driver")
    assert (stored.code, stored.permanent_number, stored.nationality) == ("TST", 7, "Testish")
    assert len(db_session.scalars(select(Driver)).all()) == 1


def test_upsert_driver_updates_a_changed_field(db_session):
    upsert_driver(db_session, DRIVER)

    result = upsert_driver(db_session, replace(DRIVER, family_name="Renamed", code=None))

    stored = db_session.get(Driver, "test_driver")
    assert result.changed == 1
    assert (stored.family_name, stored.code) == ("Renamed", None)


def test_upsert_constructor_inserts_updates_and_ignores_equal_reruns(db_session):
    assert upsert_constructor(db_session, CONSTRUCTOR).changed == 1
    assert upsert_constructor(db_session, CONSTRUCTOR).changed == 0

    result = upsert_constructor(db_session, replace(CONSTRUCTOR, name="Renamed Team"))

    assert result.changed == 1
    assert db_session.get(Constructor, "test_team").name == "Renamed Team"


@pytest.mark.parametrize("upsert", ["driver", "constructor"])
def test_upserts_do_not_commit(db_session, upsert):
    if upsert == "driver":
        upsert_driver(db_session, DRIVER)
    else:
        upsert_constructor(db_session, CONSTRUCTOR)

    db_session.rollback()

    assert db_session.scalars(select(Driver)).all() == []
    assert db_session.scalars(select(Constructor)).all() == []


def test_ingest_results_add_up():
    assert IngestResult(2) + IngestResult(3) == IngestResult(5)
    assert IngestResult().changed == 0


def test_upsert_by_id_names_a_non_id_primary_key(db_session):
    assert upsert_by_id(db_session, Season, 2030, {}, key_name="year").changed == 1
    assert upsert_by_id(db_session, Season, 2030, {}, key_name="year").changed == 0
    assert upsert_by_id(db_session, Circuit, "c", {"name": "C"}).changed == 1
    assert upsert_by_id(db_session, Circuit, "c", {"name": "D"}).changed == 1
    assert db_session.get(Circuit, "c").name == "D"


def test_upsert_by_unique_inserts_ignores_equal_reruns_and_updates(db_session):
    db_session.add_all([Season(year=2030), Circuit(id="c", name="C")])
    keys = {"season": 2030, "round": 1}
    values = {"name": "Race", "circuit_id": "c", "date": dt.date(2030, 5, 4)}

    row, inserted = upsert_by_unique(db_session, Race, keys, values)
    same_row, unchanged = upsert_by_unique(db_session, Race, keys, values)
    updated_row, updated = upsert_by_unique(db_session, Race, keys, values | {"name": "Renamed"})

    assert (inserted, unchanged, updated) == (True, False, True)
    assert row is same_row is updated_row
    assert row.id is not None
    assert (row.season, row.round, row.name) == (2030, 1, "Renamed")
    assert len(db_session.scalars(select(Race)).all()) == 1


def test_upsert_by_unique_rejects_empty_keys(db_session):
    with pytest.raises(ValueError):
        upsert_by_unique(db_session, Race, {}, {"name": "Race"})
