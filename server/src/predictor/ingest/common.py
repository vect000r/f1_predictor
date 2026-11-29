from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from predictor.db.models import Base, Constructor, Driver
from predictor.sources.jolpica import JolpicaConstructor, JolpicaDriver


@dataclass(frozen=True)
class IngestResult:
    changed: int = 0

    def __add__(self, other: "IngestResult") -> "IngestResult":
        return IngestResult(self.changed + other.changed)


def set_if_changed(row: Base, values: Mapping[str, Any]) -> bool:
    changed = False
    for name, value in values.items():
        if getattr(row, name) != value:
            setattr(row, name, value)
            changed = True
    return changed


def upsert_by_id(
    db: Session,
    model: type[Base],
    key: Any,
    values: Mapping[str, Any],
    key_name: str = "id",
) -> IngestResult:
    row = db.get(model, key)
    if row is None:
        db.add(model(**{key_name: key}, **values))
        db.flush()
        return IngestResult(1)
    changed = set_if_changed(row, values)
    db.flush()
    return IngestResult(int(changed))


def upsert_by_unique[Model: Base](
    db: Session,
    model: type[Model],
    keys: Mapping[str, Any],
    values: Mapping[str, Any],
) -> tuple[Model, bool]:
    if not keys:
        raise ValueError("keys must not be empty")
    row = db.scalars(select(model).filter_by(**keys)).one_or_none()
    if row is None:
        row = model(**(dict(keys) | dict(values)))
        db.add(row)
        db.flush()
        return row, True
    changed = set_if_changed(row, values)
    db.flush()
    return row, changed


def upsert_driver(db: Session, driver: JolpicaDriver) -> IngestResult:
    values = {
        "code": driver.code,
        "permanent_number": driver.permanent_number,
        "given_name": driver.given_name,
        "family_name": driver.family_name,
        "nationality": driver.nationality,
    }
    return upsert_by_id(db, Driver, driver.id, values)


def upsert_constructor(db: Session, constructor: JolpicaConstructor) -> IngestResult:
    values = {"name": constructor.name, "nationality": constructor.nationality}
    return upsert_by_id(db, Constructor, constructor.id, values)
