import json
from pathlib import Path

import httpx
import pytest

from predictor.sources.http import ApiClient, RateLimiter, SourceResponseError, Window
from predictor.sources.openf1 import OpenF1Client, OpenF1Driver

FIXTURES = Path(__file__).parent / "fixtures" / "openf1"
DRIVER = {"session_key": 2, "driver_number": 7}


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


@pytest.mark.parametrize(
    ("name", "session_key"),
    [("drivers_race_11420.json", 11420), ("drivers_qualifying_11416.json", 11416)],
)
def test_recorded_driver_lists_are_parsed(name, session_key):
    raw = load_fixture(name)
    client, _ = build_client(raw)

    drivers = client.drivers(session_key)

    assert len(drivers) == len(raw) == 22
    assert {driver.session_key for driver in drivers} == {session_key}
    assert len({driver.driver_number for driver in drivers}) == len(drivers)
    for row, driver in zip(raw, drivers, strict=True):
        assert driver == OpenF1Driver(
            session_key=row["session_key"],
            driver_number=row["driver_number"],
            name_acronym=row["name_acronym"],
            first_name=row["first_name"],
            last_name=row["last_name"],
            team_name=row["team_name"],
        )


def test_numbers_acronyms_and_team_names_are_read_from_the_first_row():
    client, _ = build_client(load_fixture("drivers_race_11420.json"))

    first = client.drivers(11420)[0]

    assert first == OpenF1Driver(11420, 1, "NOR", "Lando", "Norris", "McLaren")


def test_missing_name_and_team_fields_are_none():
    client, _ = build_client([DRIVER])

    assert client.drivers(2) == [OpenF1Driver(2, 7, None, None, None, None)]


def test_null_text_fields_are_none():
    row = {**DRIVER, "name_acronym": None, "team_name": None}
    client, _ = build_client([row])

    driver = client.drivers(2)[0]

    assert (driver.name_acronym, driver.team_name) == (None, None)


def test_an_empty_list_returns_no_drivers():
    assert build_client([])[0].drivers(2) == []


def test_not_found_returns_no_drivers():
    assert build_client({"detail": "No results found"}, 404)[0].drivers(2) == []


def test_the_request_uses_the_session_key():
    client, requests = build_client([])

    client.drivers(11420)

    assert [str(request.url) for request in requests] == [
        "https://api.openf1.test/v1/drivers?session_key=11420"
    ]


@pytest.mark.parametrize("body", [{"detail": "oops"}, 7, "text", [1, 2], [[]]])
def test_a_body_that_is_not_a_list_of_objects_raises(body):
    with pytest.raises(SourceResponseError):
        build_client(body)[0].drivers(2)


@pytest.mark.parametrize(
    ("row", "field"),
    [
        ({**DRIVER, "driver_number": "7"}, "driver_number"),
        ({**DRIVER, "driver_number": True}, "driver_number"),
        ({**DRIVER, "driver_number": 7.0}, "driver_number"),
        ({**DRIVER, "session_key": "2"}, "session_key"),
        ({**DRIVER, "name_acronym": 5}, "name_acronym"),
        ({**DRIVER, "first_name": ["Lando"]}, "first_name"),
        ({**DRIVER, "last_name": True}, "last_name"),
        ({**DRIVER, "team_name": 1.5}, "team_name"),
    ],
)
def test_wrong_field_types_raise_and_name_the_field(row, field):
    with pytest.raises(SourceResponseError, match=field):
        build_client([row])[0].drivers(2)


@pytest.mark.parametrize("missing", ["session_key", "driver_number"])
def test_missing_identifiers_raise(missing):
    row = {key: value for key, value in DRIVER.items() if key != missing}

    with pytest.raises(SourceResponseError, match=missing):
        build_client([row])[0].drivers(2)
