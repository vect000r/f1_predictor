import datetime as dt
from enum import StrEnum
from typing import Annotated, Any, ClassVar

from sqlalchemy import JSON, Enum, ForeignKey, MetaData, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeEngine

from predictor.db.types import UtcDateTime
from predictor.domain import DataSource, SessionKind

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

IntPk = Annotated[int, mapped_column(primary_key=True)]
StrPk = Annotated[str, mapped_column(primary_key=True)]


def enum_column(enum_class: type[StrEnum]) -> Enum:
    return Enum(
        enum_class,
        native_enum=False,
        length=32,
        values_callable=lambda members: [member.value for member in members],
    )


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map: ClassVar[dict[type, type[TypeEngine]]] = {dt.datetime: UtcDateTime}


class Season(Base):
    __tablename__ = "seasons"

    year: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)


class Circuit(Base):
    __tablename__ = "circuits"

    id: Mapped[StrPk]
    name: Mapped[str]
    locality: Mapped[str | None]
    country: Mapped[str | None]


class Race(Base):
    __tablename__ = "races"
    __table_args__ = (UniqueConstraint("season", "round"),)

    id: Mapped[IntPk]
    season: Mapped[int] = mapped_column(ForeignKey("seasons.year"))
    round: Mapped[int]
    name: Mapped[str]
    date: Mapped[dt.date]
    circuit_id: Mapped[str] = mapped_column(ForeignKey("circuits.id"))
    starts_at: Mapped[dt.datetime | None]
    cancelled: Mapped[bool] = mapped_column(default=False)

    sessions: Mapped[list["RaceSession"]] = relationship(
        back_populates="race", cascade="all, delete-orphan", passive_deletes=True
    )


class RaceSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (UniqueConstraint("race_id", "kind"),)

    id: Mapped[IntPk]
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id", ondelete="CASCADE"))
    kind: Mapped[SessionKind] = mapped_column(enum_column(SessionKind))
    starts_at: Mapped[dt.datetime | None]

    race: Mapped[Race] = relationship(back_populates="sessions")
    results: Mapped[list["SessionResult"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", passive_deletes=True
    )


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[StrPk]
    code: Mapped[str | None]
    permanent_number: Mapped[int | None]
    given_name: Mapped[str]
    family_name: Mapped[str]
    nationality: Mapped[str | None]


class Constructor(Base):
    __tablename__ = "constructors"

    id: Mapped[StrPk]
    name: Mapped[str]
    nationality: Mapped[str | None]


class SessionResult(Base):
    __tablename__ = "session_results"
    __table_args__ = (UniqueConstraint("session_id", "driver_id"),)

    id: Mapped[IntPk]
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    constructor_id: Mapped[str] = mapped_column(ForeignKey("constructors.id"))
    car_number: Mapped[int | None]
    position: Mapped[int | None]
    position_text: Mapped[str]
    grid: Mapped[int | None]
    points: Mapped[float] = mapped_column(default=0)
    status: Mapped[str | None]
    laps: Mapped[int | None]
    q1: Mapped[str | None]
    q2: Mapped[str | None]
    q3: Mapped[str | None]
    source: Mapped[DataSource] = mapped_column(enum_column(DataSource))
    updated_at: Mapped[dt.datetime]

    session: Mapped[RaceSession] = relationship(back_populates="results")
    driver: Mapped[Driver] = relationship()
    constructor: Mapped[Constructor] = relationship()


class DriverStanding(Base):
    __tablename__ = "driver_standings"
    __table_args__ = (UniqueConstraint("season", "round", "driver_id"),)

    id: Mapped[IntPk]
    season: Mapped[int] = mapped_column(ForeignKey("seasons.year"))
    round: Mapped[int]
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"))
    constructor_id: Mapped[str | None] = mapped_column(ForeignKey("constructors.id"))
    position: Mapped[int | None]
    points: Mapped[float]
    wins: Mapped[int]


class ConstructorStanding(Base):
    __tablename__ = "constructor_standings"
    __table_args__ = (UniqueConstraint("season", "round", "constructor_id"),)

    id: Mapped[IntPk]
    season: Mapped[int] = mapped_column(ForeignKey("seasons.year"))
    round: Mapped[int]
    constructor_id: Mapped[str] = mapped_column(ForeignKey("constructors.id"))
    position: Mapped[int | None]
    points: Mapped[float]
    wins: Mapped[int]


class SyncTaskState(Base):
    __tablename__ = "sync_task_state"

    key: Mapped[StrPk]
    last_attempt_at: Mapped[dt.datetime | None]
    last_success_at: Mapped[dt.datetime | None]
    last_status: Mapped[str | None]
    consecutive_failures: Mapped[int] = mapped_column(default=0)


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id: Mapped[IntPk]
    started_at: Mapped[dt.datetime]
    finished_at: Mapped[dt.datetime | None]
    status: Mapped[str]
    tasks_run: Mapped[int] = mapped_column(default=0)
    tasks_failed: Mapped[int] = mapped_column(default=0)
    error_summary: Mapped[str | None] = mapped_column(String(500))


class PracticeAggregate(Base):
    __tablename__ = "practice_aggregates"

    race_id: Mapped[int] = mapped_column(
        ForeignKey("races.id", ondelete="CASCADE"), primary_key=True
    )
    session_type: Mapped[StrPk]
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"), primary_key=True)
    best_lap_ms: Mapped[int | None]
    s1_ms: Mapped[int | None]
    s2_ms: Mapped[int | None]
    s3_ms: Mapped[int | None]
    speed_trap_kph: Mapped[float | None]
    long_run_pace_ms: Mapped[float | None]
    long_run_deg_ms: Mapped[float | None]
    stints: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)


class SessionWeatherSummary(Base):
    __tablename__ = "session_weather"

    race_id: Mapped[int] = mapped_column(
        ForeignKey("races.id", ondelete="CASCADE"), primary_key=True
    )
    session_type: Mapped[StrPk]
    rainfall_share: Mapped[float | None]
    track_temp_c: Mapped[float | None]
    air_temp_c: Mapped[float | None]
    wet: Mapped[bool]
