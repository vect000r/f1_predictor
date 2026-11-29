from datetime import UTC, datetime

from predictor.api.schemas.common import CircuitRef, ConstructorRef, DriverRef, SessionRef
from predictor.db.models import Circuit, Constructor, Driver
from predictor.domain import SessionKind


def test_reference_schemas_are_built_from_orm_rows(db):
    driver = Driver(id="driver_one", code=None, given_name="Given", family_name="Family")
    constructor = Constructor(id="team_one", name="Team One")
    circuit = Circuit(id="circuit_one", name="Circuit One", locality=None, country="Country")
    db.add_all([driver, constructor, circuit])
    db.flush()

    assert DriverRef.model_validate(driver).model_dump() == {
        "id": "driver_one",
        "code": None,
        "given_name": "Given",
        "family_name": "Family",
    }
    assert ConstructorRef.model_validate(constructor).model_dump() == {
        "id": "team_one",
        "name": "Team One",
    }
    assert CircuitRef.model_validate(circuit).model_dump() == {
        "id": "circuit_one",
        "name": "Circuit One",
        "locality": None,
        "country": "Country",
    }


def test_session_times_serialize_as_utc_with_z():
    session = SessionRef(
        kind=SessionKind.QUALIFYING,
        starts_at=datetime(2031, 3, 15, 5, 0, tzinfo=UTC),
        has_results=True,
    )

    assert session.model_dump(mode="json") == {
        "kind": "qualifying",
        "starts_at": "2031-03-15T05:00:00Z",
        "has_results": True,
    }
