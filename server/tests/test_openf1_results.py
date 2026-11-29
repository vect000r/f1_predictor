import json
from pathlib import Path

import httpx
import pytest

from predictor.sources.http import ApiClient, RateLimiter, SourceResponseError, Window
from predictor.sources.openf1 import OpenF1Client, format_lap_time

FIXTURES = Path(__file__).parent / "fixtures" / "openf1"
MEETING = {"meeting_key": 1, "meeting_name": "Test GP", "date_start": "2031-05-01T10:00:00"}
SESSION = {
    "session_key": 2,
    "meeting_key": 1,
    "session_name": "Race",
    "date_start": "2031-05-03T12:00:00Z",
    "date_end": "2031-05-03T14:00:00Z",
    "year": 2031,
}
RESULT = {"session_key": 2, "driver_number": 7, "position": 1}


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


def test_race_positions_points_and_flags_are_parsed():
    raw = load_fixture("session_result_race_11420.json")
    client, _ = build_client(raw)

    results = client.session_results(11420)

    assert len(results) == len(raw)
    winner = results[0]
    assert (winner.session_key, winner.driver_number, winner.position) == (11420, 3, 1)
    assert (winner.points, winner.laps, winner.durations) == (25.0, 50, ())
    assert [result.points for result in results[:3]] == [25.0, 18.0, 15.0]
    assert sum(result.dnf for result in results) == sum(row["dnf"] for row in raw)
    did_not_start = next(result for result in results if result.dns)
    assert (did_not_start.position, did_not_start.laps) == (None, 0)


def test_qualifying_durations_have_three_entries():
    raw = load_fixture("session_result_qualifying_11416.json")
    client, _ = build_client(raw)

    results = client.session_results(11416)

    assert all(len(result.durations) == 3 for result in results)
    assert results[0].durations == (94.684, 95.086, 93.893)
    assert results[0].points == 0.0
    eliminated = next(result for result in results if None in result.durations)
    assert eliminated.durations == (95.04, 95.197, None)


def test_missing_fields_get_defaults():
    client, _ = build_client([{"session_key": 2, "driver_number": 7}])

    result = client.session_results(2)[0]

    assert result.position is None
    assert result.laps is None
    assert result.points == 0.0
    assert (result.dnf, result.dns, result.dsq) == (False, False, False)
    assert result.durations == ()


def test_integer_points_are_read_as_floats():
    client, _ = build_client([{**RESULT, "points": 25}])

    assert client.session_results(2)[0].points == 25.0


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (83.456, "1:23.456"),
        (45.1, "0:45.100"),
        (60, "1:00.000"),
        (5259.624, "87:39.624"),
        (None, None),
    ],
)
def test_format_lap_time(seconds, expected):
    assert format_lap_time(seconds) == expected


@pytest.mark.parametrize("method", ["meetings", "sessions", "session_results"])
@pytest.mark.parametrize("body", [{"detail": "oops"}, 7, "text", [1, 2], [[]]])
def test_non_list_bodies_and_non_object_rows_raise(method, body):
    client, _ = build_client(body)

    with pytest.raises(SourceResponseError):
        getattr(client, method)(1)


@pytest.mark.parametrize("method", ["meetings", "sessions", "session_results"])
def test_not_found_and_empty_bodies_return_no_rows(method):
    assert getattr(build_client({"detail": "none"}, 404)[0], method)(1) == []
    assert getattr(build_client([])[0], method)(1) == []


@pytest.mark.parametrize(
    ("method", "row", "field"),
    [
        ("meetings", {**MEETING, "is_cancelled": "false"}, "is_cancelled"),
        ("meetings", {**MEETING, "meeting_key": True}, "meeting_key"),
        ("meetings", {**MEETING, "meeting_name": 5}, "meeting_name"),
        ("meetings", {**MEETING, "country_name": 5}, "country_name"),
        ("sessions", {**SESSION, "is_cancelled": 1}, "is_cancelled"),
        ("sessions", {**SESSION, "year": "2031"}, "year"),
        ("sessions", {**SESSION, "session_key": 2.0}, "session_key"),
        ("sessions", {**SESSION, "session_name": ["Race"]}, "session_name"),
        ("sessions", {**SESSION, "date_start": 20310503}, "date_start"),
        ("session_results", {**RESULT, "position": True}, "position"),
        ("session_results", {**RESULT, "position": "1"}, "position"),
        ("session_results", {**RESULT, "driver_number": "7"}, "driver_number"),
        ("session_results", {**RESULT, "number_of_laps": 50.5}, "number_of_laps"),
        ("session_results", {**RESULT, "dnf": "false"}, "dnf"),
        ("session_results", {**RESULT, "dns": 0}, "dns"),
        ("session_results", {**RESULT, "dsq": "no"}, "dsq"),
        ("session_results", {**RESULT, "points": True}, "points"),
        ("session_results", {**RESULT, "points": "25"}, "points"),
        ("session_results", {**RESULT, "duration": [90.1, "91.2", None]}, "duration"),
    ],
)
def test_wrong_field_types_raise_and_name_the_field(method, row, field):
    client, _ = build_client([row])

    with pytest.raises(SourceResponseError, match=field):
        getattr(client, method)(1)


@pytest.mark.parametrize("method", ["meetings", "sessions", "session_results"])
def test_missing_required_fields_raise(method):
    client, _ = build_client([{}])

    with pytest.raises(SourceResponseError):
        getattr(client, method)(1)


def test_unparseable_datetime_raises():
    client, _ = build_client([{**MEETING, "date_start": "not a date"}])

    with pytest.raises(SourceResponseError):
        client.meetings(1)


def test_session_results_request_uses_the_session_key():
    client, requests = build_client([])

    client.session_results(11420)

    assert [str(request.url) for request in requests] == [
        "https://api.openf1.test/v1/session_result?session_key=11420"
    ]
