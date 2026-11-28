from datetime import datetime

from pydantic import BaseModel, ConfigDict

from predictor.domain import SessionKind


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DriverRef(ApiModel):
    id: str
    code: str | None
    given_name: str
    family_name: str


class ConstructorRef(ApiModel):
    id: str
    name: str


class CircuitRef(ApiModel):
    id: str
    name: str
    locality: str | None
    country: str | None


class SessionRef(ApiModel):
    kind: SessionKind
    starts_at: datetime | None
    has_results: bool
