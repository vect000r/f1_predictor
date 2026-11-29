import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from predictor.domain import SessionKind
from predictor.settings import Settings
from predictor.sources.http import ApiClient, RateLimiter, SourceResponseError, Window
from predictor.sources.openf1 import OpenF1Client, create_openf1_client, session_kind

FIXTURES = Path(__file__).parent / "fixtures" / "openf1"


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text())


def build_client(body, status=200):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(status, json=body)

    api = ApiClient(
        source="openf1",
        base_url="https://api.openf1.test/v1",
        user_agent="TestAgent/1.0",
        timeout=5,
        max_attempts=1,
        rate_limiter=RateLimiter([Window(1000, 1)]),
        transport=httpx.MockTransport(handler),
    )
    return OpenF1Client(api), requests


def test_cancelled_meetings_are_flagged():
    raw = load_fixture("meetings_2026.json")
    client, _ = build_client(raw)

    meetings = client.meetings(2026)

    assert len(meetings) == len(raw)
    cancelled = {meeting.name for meeting in meetings if meeting.is_cancelled}
    assert cancelled == {row["meeting_name"] for row in raw if row["is_cancelled"]}
    assert len(cancelled) == 2


def test_meeting_fields_are_parsed_as_aware_utc():
    client, _ = build_client(load_fixture("meetings_2026.json"))

    first = client.meetings(2026)[0]

    assert first.meeting_key == 1304
    assert first.name == "Pre-Season Testing"
    assert first.country_name == "Bahrain"
    assert first.date_start == datetime(2026, 2, 11, 7, 0, tzinfo=UTC)
    assert not first.is_cancelled


def test_session_kinds_are_mapped_and_practice_has_no_kind():
    raw = load_fixture("sessions_2026.json")
    client, _ = build_client(raw)

    sessions = client.sessions(2026)

    expected = {
        "Race": SessionKind.RACE,
        "Qualifying": SessionKind.QUALIFYING,
        "Sprint": SessionKind.SPRINT,
        "Sprint Qualifying": SessionKind.SPRINT_QUALIFYING,
    }
    for row, session in zip(raw, sessions, strict=True):
        assert session.kind == expected.get(row["session_name"])
    assert {session.kind for session in sessions} == {*expected.values(), None}


def test_session_fields_and_cancellation_are_parsed():
    raw = load_fixture("sessions_2026.json")
    client, _ = build_client(raw)

    sessions = client.sessions(2026)

    first = sessions[0]
    assert (first.session_key, first.meeting_key, first.year) == (11465, 1304, 2026)
    assert first.kind is None
    assert (first.country_name, first.circuit_short_name) == ("Bahrain", "Sakhir")
    assert first.date_end == datetime(2026, 2, 11, 16, 0, tzinfo=UTC)
    assert sum(session.is_cancelled for session in sessions) == sum(
        row["is_cancelled"] for row in raw
    )


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Sprint Shootout", SessionKind.SPRINT_QUALIFYING),
        ("Practice 1", None),
        ("Day 2", None),
        (None, None),
    ],
)
def test_session_name_mapping_edge_cases(name, kind):
    assert session_kind(name) is kind


def test_missing_is_cancelled_defaults_to_false():
    meeting = {"meeting_key": 1, "meeting_name": "Test GP", "date_start": "2031-05-01T10:00:00"}
    session = {
        "session_key": 2,
        "meeting_key": 1,
        "session_name": "Race",
        "date_start": "2031-05-03T12:00:00Z",
        "date_end": "2031-05-03T14:00:00+02:00",
        "year": 2031,
    }

    parsed_meeting = build_client([meeting])[0].meetings(2031)[0]
    parsed_session = build_client([session])[0].sessions(2031)[0]

    assert parsed_meeting.is_cancelled is False
    assert parsed_meeting.date_start == datetime(2031, 5, 1, 10, 0, tzinfo=UTC)
    assert parsed_session.is_cancelled is False
    assert parsed_session.date_end == datetime(2031, 5, 3, 12, 0, tzinfo=UTC)
    assert parsed_session.country_name is None


@pytest.mark.parametrize(("body", "status"), [([], 200), ({"detail": "No results found"}, 404)])
def test_empty_list_and_not_found_return_no_rows(body, status):
    client, _ = build_client(body, status)

    assert client.meetings(2031) == []
    assert client.sessions(2031) == []


@pytest.mark.parametrize("body", [[{"session_key": 1}], {"unexpected": "shape"}, 7])
def test_unexpected_bodies_raise_a_response_error(body):
    client, _ = build_client(body)

    with pytest.raises(SourceResponseError):
        client.sessions(2031)


def test_requests_use_the_year_parameter():
    client, requests = build_client([])

    client.meetings(2031)
    client.sessions(2032)

    assert [str(request.url) for request in requests] == [
        "https://api.openf1.test/v1/meetings?year=2031",
        "https://api.openf1.test/v1/sessions?year=2032",
    ]


def test_factory_uses_the_settings():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=[])

    settings = Settings(
        _env_file=None,
        openf1_base_url="https://api.openf1.test/v1",
        user_agent="TestAgent/1.0",
    )

    client = create_openf1_client(settings, httpx.MockTransport(handler))
    client.meetings(2031)

    assert client._api._rate_limiter._windows == (Window(2, 1), Window(25, 60))
    assert str(requests[0].url) == "https://api.openf1.test/v1/meetings?year=2031"
    assert requests[0].headers["User-Agent"] == "TestAgent/1.0"
