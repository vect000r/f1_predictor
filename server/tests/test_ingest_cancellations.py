import datetime as dt

from factories import make_circuit, make_constructor, make_driver, make_race, make_result
from predictor.domain import SessionKind
from predictor.ingest.cancellations import apply_cancellations
from predictor.sources.openf1 import OpenF1Meeting, OpenF1Session

SEASON = 2030
MEETING = 100
RACE_START = dt.datetime(2030, 5, 4, 13, 0, tzinfo=dt.UTC)


def make_meeting(country="Testland", cancelled=True, meeting_key=MEETING, start=RACE_START):
    return OpenF1Meeting(
        meeting_key=meeting_key,
        name="Test Grand Prix",
        country_name=country,
        date_start=start,
        is_cancelled=cancelled,
    )


def make_session(kind, start=RACE_START, meeting_key=MEETING, country="Testland"):
    return OpenF1Session(
        session_key=1,
        meeting_key=meeting_key,
        kind=kind,
        date_start=start,
        date_end=start + dt.timedelta(hours=2),
        year=SEASON,
        country_name=country,
        circuit_short_name="Test",
        is_cancelled=True,
    )


def make_country_race(db, round_number, starts_at, country="Testland"):
    circuit = make_circuit(db, f"circuit_{round_number}", country=country)
    return make_race(db, SEASON, round_number, starts_at=starts_at, circuit=circuit)


def test_a_cancelled_meeting_cancels_the_matched_race_and_a_rerun_changes_nothing(db_session):
    race = make_country_race(db_session, 1, RACE_START)
    sessions = [make_session(SessionKind.RACE)]

    first = apply_cancellations(db_session, SEASON, [make_meeting()], sessions)
    second = apply_cancellations(db_session, SEASON, [make_meeting()], sessions)

    assert race.cancelled is True
    assert (first.changed, second.changed) == (1, 0)


def test_a_race_with_results_is_left_alone(db_session):
    race = make_country_race(db_session, 1, RACE_START)
    make_result(
        db_session,
        race,
        "race",
        make_driver(db_session, "ann"),
        make_constructor(db_session, "team_a"),
        1,
    )

    result = apply_cancellations(
        db_session, SEASON, [make_meeting()], [make_session(SessionKind.RACE)]
    )

    assert race.cancelled is False
    assert result.changed == 0


def test_qualifying_results_do_not_protect_a_race_from_cancellation(db_session):
    race = make_country_race(db_session, 1, RACE_START)
    make_result(
        db_session,
        race,
        "qualifying",
        make_driver(db_session, "ann"),
        make_constructor(db_session, "team_a"),
        1,
    )

    apply_cancellations(db_session, SEASON, [make_meeting()], [make_session(SessionKind.RACE)])

    assert race.cancelled is True


def test_a_meeting_that_is_not_cancelled_never_uncancels_a_race(db_session):
    race = make_country_race(db_session, 1, RACE_START)
    race.cancelled = True

    result = apply_cancellations(
        db_session,
        SEASON,
        [make_meeting(cancelled=False)],
        [make_session(SessionKind.RACE)],
    )

    assert race.cancelled is True
    assert result.changed == 0


def test_a_meeting_without_sessions_matches_by_country_and_start(db_session):
    race = make_country_race(db_session, 1, RACE_START)
    other = make_country_race(
        db_session, 2, RACE_START + dt.timedelta(days=14), country="Elsewhere"
    )

    apply_cancellations(db_session, SEASON, [make_meeting()], [])

    assert race.cancelled is True
    assert other.cancelled is False


def test_a_cancelled_united_states_meeting_cancels_the_usa_race(db_session):
    race = make_country_race(db_session, 1, RACE_START, country="USA")
    qualifying_only = [
        make_session(
            SessionKind.QUALIFYING,
            start=RACE_START - dt.timedelta(days=2),
            country="United States",
        )
    ]

    apply_cancellations(
        db_session, SEASON, [make_meeting(country="United States")], qualifying_only
    )

    assert race.cancelled is True


def test_an_unmatched_meeting_changes_nothing(db_session):
    race = make_country_race(db_session, 1, RACE_START, country="Elsewhere")

    result = apply_cancellations(db_session, SEASON, [make_meeting()], [])

    assert race.cancelled is False
    assert result.changed == 0
