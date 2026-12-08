import datetime as dt

import pytest

from factories import make_circuit, make_race
from predictor.domain import SessionKind
from predictor.ingest.openf1_races import canonical_country, find_openf1_session, match_race
from predictor.sources.openf1 import OpenF1Session

SEASON = 2030
MEETING = 100
RACE_START = dt.datetime(2030, 5, 4, 13, 0, tzinfo=dt.UTC)


def make_session(kind, start, meeting_key=MEETING, country="Testland", session_key=1):
    return OpenF1Session(
        session_key=session_key,
        meeting_key=meeting_key,
        kind=kind,
        date_start=start,
        date_end=start + dt.timedelta(hours=2),
        year=SEASON,
        country_name=country,
        circuit_short_name="Test",
        is_cancelled=False,
    )


def make_country_race(db, round_number, starts_at, country="Testland", circuit_id=None):
    circuit = make_circuit(db, circuit_id or f"circuit_{round_number}", country=country)
    return make_race(db, SEASON, round_number, starts_at=starts_at, circuit=circuit)


def test_find_openf1_session_returns_the_session_of_that_kind_and_meeting():
    sessions = [
        make_session(SessionKind.QUALIFYING, RACE_START, session_key=1),
        make_session(SessionKind.RACE, RACE_START, session_key=2),
        make_session(SessionKind.SPRINT, RACE_START, session_key=3),
        make_session(SessionKind.RACE, RACE_START, meeting_key=MEETING + 1, session_key=4),
        make_session(None, RACE_START, session_key=5),
    ]

    assert find_openf1_session(sessions, MEETING, SessionKind.RACE).session_key == 2
    assert find_openf1_session(sessions, MEETING, SessionKind.SPRINT).session_key == 3
    assert find_openf1_session(sessions, MEETING, SessionKind.QUALIFYING).session_key == 1
    assert find_openf1_session(sessions, MEETING, SessionKind.SPRINT_QUALIFYING) is None
    assert find_openf1_session(sessions, MEETING + 2, SessionKind.RACE) is None


def test_a_race_matches_by_the_race_session_date_within_one_day(db):
    near = make_country_race(db, 1, RACE_START + dt.timedelta(hours=20))
    make_country_race(db, 2, RACE_START + dt.timedelta(days=7))
    sessions = [make_session(SessionKind.RACE, RACE_START)]

    assert match_race(db, SEASON, MEETING, sessions) is near


def test_the_closest_race_wins_and_a_race_beyond_a_day_does_not_match_by_date(db):
    closer = make_country_race(db, 1, RACE_START + dt.timedelta(hours=2), country="Elsewhere")
    make_country_race(db, 2, RACE_START + dt.timedelta(hours=20), country="Elsewhere")
    sessions = [make_session(SessionKind.RACE, RACE_START)]

    assert match_race(db, SEASON, MEETING, sessions) is closer
    far_sessions = [make_session(SessionKind.RACE, RACE_START + dt.timedelta(days=2))]
    assert match_race(db, SEASON, MEETING, far_sessions) is None


def test_a_race_without_a_time_matches_by_its_date(db):
    race = make_race(db, SEASON, 1, date=RACE_START.date())
    sessions = [make_session(SessionKind.RACE, RACE_START)]

    assert match_race(db, SEASON, MEETING, sessions) is race


def test_the_country_fallback_ignores_case_and_allows_three_days(db):
    race = make_country_race(db, 1, RACE_START, country="Testland")
    make_country_race(db, 2, RACE_START + dt.timedelta(days=1), country="Elsewhere")
    qualifying_only = [
        make_session(SessionKind.QUALIFYING, RACE_START - dt.timedelta(days=2), country="TESTLAND")
    ]

    assert match_race(db, SEASON, MEETING, qualifying_only) is race


def test_the_country_fallback_applies_when_the_race_date_is_too_far_off(db):
    race = make_country_race(db, 1, RACE_START, country="Testland")
    sessions = [
        make_session(SessionKind.RACE, RACE_START + dt.timedelta(days=2), session_key=1),
        make_session(SessionKind.QUALIFYING, RACE_START + dt.timedelta(days=1), session_key=2),
    ]

    assert match_race(db, SEASON, MEETING, sessions) is race


def test_no_match_for_another_country_a_distant_date_another_season_or_no_sessions(db):
    make_country_race(db, 1, RACE_START, country="Testland")
    qualifying = [make_session(SessionKind.QUALIFYING, RACE_START, country="Otherland")]
    distant = [make_session(SessionKind.QUALIFYING, RACE_START + dt.timedelta(days=5))]
    no_country = [make_session(SessionKind.QUALIFYING, RACE_START, country=None)]

    assert match_race(db, SEASON, MEETING, qualifying) is None
    assert match_race(db, SEASON, MEETING, distant) is None
    assert match_race(db, SEASON, MEETING, no_country) is None
    assert match_race(db, SEASON + 1, MEETING, qualifying) is None
    assert match_race(db, SEASON, MEETING, []) is None
    assert match_race(db, SEASON, MEETING + 1, qualifying) is None


@pytest.mark.parametrize(
    ("variants", "expected"),
    [
        (("USA", "usa ", "United States"), "united states"),
        (("UK", " uk", "United Kingdom"), "united kingdom"),
        (("UAE", "uae", "United Arab Emirates"), "united arab emirates"),
    ],
)
def test_canonical_country_maps_aliases_to_one_value(variants, expected):
    assert {canonical_country(variant) for variant in variants} == {expected}


def test_an_unknown_country_passes_through_casefolded():
    assert canonical_country(" Testland ") == "testland"


@pytest.mark.parametrize(
    ("stored", "openf1"),
    [
        ("USA", "United States"),
        ("UK", "United Kingdom"),
        ("UAE", "United Arab Emirates"),
    ],
)
def test_the_country_fallback_matches_jolpica_aliases(db, stored, openf1):
    race = make_country_race(db, 1, RACE_START, country=stored)
    qualifying_only = [
        make_session(SessionKind.QUALIFYING, RACE_START - dt.timedelta(days=2), country=openf1)
    ]

    assert match_race(db, SEASON, MEETING, qualifying_only) is race
