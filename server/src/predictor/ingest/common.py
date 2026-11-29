from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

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


def upsert_by_key(
    db: Session, model: type[Base], key: str, values: Mapping[str, Any]
) -> IngestResult:
    row = db.get(model, key)
    if row is None:
        db.add(model(id=key, **values))
        db.flush()
        return IngestResult(1)
    changed = set_if_changed(row, values)
    db.flush()
    return IngestResult(int(changed))


def upsert_driver(db: Session, driver: JolpicaDriver) -> IngestResult:
    values = {
        "code": driver.code,
        "permanent_number": driver.permanent_number,
        "given_name": driver.given_name,
        "family_name": driver.family_name,
        "nationality": driver.nationality,
    }
    return upsert_by_key(db, Driver, driver.id, values)


def upsert_constructor(db: Session, constructor: JolpicaConstructor) -> IngestResult:
    values = {"name": constructor.name, "nationality": constructor.nationality}
    return upsert_by_key(db, Constructor, constructor.id, values)
