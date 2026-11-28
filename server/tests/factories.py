import datetime as dt

from predictor.db.models import (
    Circuit,
    Constructor,
    ConstructorStanding,
    Driver,
    DriverStanding,
    Race,
    RaceSession,
    Season,
    SessionResult,
    SyncRun,
)
from predictor.domain import DataSource, SessionKind

DEFAULT_KINDS = (SessionKind.QUALIFYING, SessionKind.RACE)
DEFAULT_CIRCUIT_ID = "test_circuit"
DAYS_BETWEEN_DEFAULT_ROUNDS = 7
DAYS_BEFORE_RACE_FOR_OTHER_SESSIONS = 1
RETIRED_POSITION_TEXT = "R"


def save(db, row):
    db.add(row)
    db.flush()
    return row


def make_season(db, year):
    return db.get(Season, year) or save(db, Season(year=year))


def make_circuit(db, circuit_id=DEFAULT_CIRCUIT_ID, **extra):
    existing = db.get(Circuit, circuit_id)
    if existing is not None:
        return existing
    fields = {"name": circuit_id.replace("_", " ").title(), **extra}
    return save(db, Circuit(id=circuit_id, **fields))


def default_race_date(season, round_number):
    first_day = dt.date(season, 1, 1)
    return first_day + dt.timedelta(days=DAYS_BETWEEN_DEFAULT_ROUNDS * round_number)


def session_start(kind, race_start):
    if race_start is None or kind is SessionKind.RACE:
        return race_start
    return race_start - dt.timedelta(days=DAYS_BEFORE_RACE_FOR_OTHER_SESSIONS)


def make_race(
    db,
    season,
    round_number,
    starts_at=None,
    kinds=DEFAULT_KINDS,
    cancelled=False,
    date=None,
    circuit=None,
    **extra,
):
    make_season(db, season)
    circuit = circuit or make_circuit(db)
    race_date = date or (starts_at.date() if starts_at else default_race_date(season, round_number))
    fields = {"name": f"Round {round_number} Grand Prix", **extra}
    race = Race(
        season=season,
        round=round_number,
        date=race_date,
        starts_at=starts_at,
        cancelled=cancelled,
        circuit_id=circuit.id,
        **fields,
    )
    for kind in kinds:
        session_kind = SessionKind(kind)
        race.sessions.append(
            RaceSession(kind=session_kind, starts_at=session_start(session_kind, starts_at))
        )
    return save(db, race)


def make_driver(db, driver_id="driver_a", **extra):
    fields = {
        "given_name": driver_id.split("_")[0].title(),
        "family_name": driver_id.split("_")[-1].title(),
        **extra,
    }
    return save(db, Driver(id=driver_id, **fields))


def make_constructor(db, constructor_id="team_a", **extra):
    fields = {"name": constructor_id.replace("_", " ").title(), **extra}
    return save(db, Constructor(id=constructor_id, **fields))


def find_or_add_session(db, race, kind):
    session_kind = SessionKind(kind)
    for session in race.sessions:
        if session.kind is session_kind:
            return session
    race_session = RaceSession(race_id=race.id, kind=session_kind)
    race.sessions.append(race_session)
    db.flush()
    return race_session


def make_result(db, race, kind, driver, constructor, position, points=0, source="jolpica", **extra):
    race_session = find_or_add_session(db, race, kind)
    fields = {
        "position_text": str(position) if position is not None else RETIRED_POSITION_TEXT,
        "updated_at": dt.datetime.now(dt.UTC),
        **extra,
    }
    return save(
        db,
        SessionResult(
            session_id=race_session.id,
            driver_id=driver.id,
            constructor_id=constructor.id,
            position=position,
            points=points,
            source=DataSource(source),
            **fields,
        ),
    )


def make_driver_standing(
    db, season, round_number, driver, position, points, wins=0, constructor=None
):
    make_season(db, season)
    return save(
        db,
        DriverStanding(
            season=season,
            round=round_number,
            driver_id=driver.id,
            constructor_id=constructor.id if constructor else None,
            position=position,
            points=points,
            wins=wins,
        ),
    )


def make_constructor_standing(db, season, round_number, constructor, position, points, wins=0):
    make_season(db, season)
    return save(
        db,
        ConstructorStanding(
            season=season,
            round=round_number,
            constructor_id=constructor.id,
            position=position,
            points=points,
            wins=wins,
        ),
    )


def make_sync_run(db, status="ok", started_at=None, finished_at=None, **extra):
    started = started_at or dt.datetime.now(dt.UTC)
    return save(db, SyncRun(started_at=started, finished_at=finished_at, status=status, **extra))
