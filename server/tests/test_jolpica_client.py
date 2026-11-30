import json
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest

from predictor.domain import SessionKind
from predictor.settings import Settings
from predictor.sources.http import ApiClient, RateLimiter, SourceResponseError, Window
from predictor.sources.jolpica import JolpicaClient, create_jolpica_client

FIXTURES = Path(__file__).parent / "fixtures" / "jolpica"
BASE_URL = "https://api.jolpi.ca/ergast/f1"


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text())


def schedule_payload(races, total=None, limit=100, offset=0):
    return {
        "MRData": {
            "limit": str(limit),
            "offset": str(offset),
            "total": str(len(races) if total is None else total),
            "RaceTable": {"Races": races},
        }
    }


def make_race_row(**overrides):
    row = {
        "season": "2030",
        "round": "1",
        "raceName": "Test Grand Prix",
        "Circuit": {
            "circuitId": "test_circuit",
            "circuitName": "Test Circuit",
            "Location": {"locality": "Testville", "country": "Testland"},
        },
        "date": "2030-05-04",
        "time": "13:00:00Z",
    }
    row.update(overrides)
    return row


def make_client(handler, page_size=100):
    api = ApiClient(
        source="jolpica",
        base_url=BASE_URL,
        user_agent="test-agent",
        timeout=5,
        max_attempts=1,
        rate_limiter=RateLimiter([Window(1000, 1)]),
        transport=httpx.MockTransport(handler),
    )
    return JolpicaClient(api, page_size=page_size)


def respond_with(payload):
    return make_client(lambda request: httpx.Response(200, json=payload))


@pytest.fixture
def schedule():
    return respond_with(load_fixture("races.json")).schedule(2026)


def test_recorded_schedule_is_parsed_through_the_client(schedule):
    first = schedule[0]

    assert [race.round for race in schedule] == list(range(1, 24))
    assert {race.season for race in schedule} == {2026}
    assert (first.name, first.circuit.id) == ("Australian Grand Prix", "albert_park")
    assert first.date == date(2026, 3, 8)
    assert first.starts_at == datetime(2026, 3, 8, 4, 0, tzinfo=UTC)
    assert first.sessions[-1].kind is SessionKind.RACE


def test_a_recorded_sprint_weekend_is_in_chronological_order(schedule):
    sprint_round = next(race for race in schedule if race.round == 2)
    times = [session.starts_at for session in sprint_round.sessions]

    assert {session.kind for session in sprint_round.sessions} == set(SessionKind)
    assert times == sorted(times)
    assert sprint_round.sessions[-1].kind is SessionKind.RACE


def test_pagination_collects_every_race_once():
    pages = {offset: load_fixture(f"races_page_{offset}.json") for offset in (0, 10, 20)}
    requested_offsets = []

    def handler(request):
        offset = int(request.url.params["offset"])
        requested_offsets.append(offset)
        assert request.url.params["limit"] == "10"
        return httpx.Response(200, json=pages[offset])

    races = make_client(handler, page_size=10).schedule(2026)

    assert requested_offsets == [0, 10, 20]
    assert [race.round for race in races] == list(range(1, 24))


def test_current_schedule_uses_the_current_path():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        return httpx.Response(200, json=schedule_payload([make_race_row()]))

    races = make_client(handler).current_schedule()

    assert paths == ["/ergast/f1/current/races/"]
    assert races[0].season == 2030


def test_empty_table_and_not_found_return_empty_lists():
    assert respond_with(schedule_payload([])).schedule(2030) == []
    assert make_client(lambda request: httpx.Response(404)).schedule(2030) == []


def test_a_race_without_time_keeps_its_date():
    row = make_race_row()
    del row["time"]

    race = respond_with(schedule_payload([row])).schedule(2030)[0]

    assert (race.date, race.starts_at) == (date(2030, 5, 4), None)


@pytest.mark.parametrize(
    "broken_row",
    [
        make_race_row(Circuit={"circuitId": "c", "circuitName": "C", "Location": "somewhere"}),
        make_race_row(Sprint="saturday"),
        make_race_row(Circuit="albert_park"),
        ["not", "a", "race"],
        "not a race",
    ],
)
def test_wrongly_typed_rows_become_source_response_errors(broken_row):
    client = respond_with(schedule_payload([broken_row]))

    with pytest.raises(SourceResponseError) as error:
        client.schedule(2030)

    assert error.value.source == "jolpica"
    assert "saturday" not in str(error.value)


@pytest.mark.parametrize(
    "payload",
    [
        {"unexpected": 1},
        {"MRData": {"limit": "100", "offset": "0", "total": "1", "RaceTable": []}},
        [],
    ],
)
def test_malformed_envelopes_become_source_response_errors(payload):
    with pytest.raises(SourceResponseError):
        respond_with(payload).schedule(2030)


def capped_server(total, reported_limit, requests):
    all_rows = [make_race_row(round=str(number)) for number in range(1, total + 1)]

    def handler(request):
        requests.append(request)
        offset = int(request.url.params["offset"])
        page = all_rows[offset : offset + reported_limit]
        return httpx.Response(
            200, json=schedule_payload(page, total=total, limit=reported_limit, offset=offset)
        )

    return handler


def test_a_server_that_caps_the_limit_still_returns_every_race_once():
    requests = []

    races = make_client(capped_server(23, 10, requests), page_size=100).schedule(2030)

    assert [int(request.url.params["limit"]) for request in requests] == [100, 100, 100]
    assert [int(request.url.params["offset"]) for request in requests] == [0, 10, 20]
    assert [race.round for race in races] == list(range(1, 24))


def test_a_reported_limit_of_zero_is_an_error_while_rows_remain():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=schedule_payload([make_race_row()], total=5, limit=0))

    with pytest.raises(SourceResponseError, match="limit of 0"):
        make_client(handler).schedule(2030)

    assert len(requests) == 1


@pytest.mark.parametrize("reported_offset", [0, 5])
def test_a_server_that_does_not_advance_is_stopped(reported_offset):
    requests = []

    def handler(request):
        requests.append(request)
        rows = [make_race_row() for _ in range(10)]
        payload = schedule_payload(rows, total=50, limit=10, offset=reported_offset)
        return httpx.Response(200, json=payload)

    with pytest.raises(SourceResponseError, match="unexpected offset"):
        make_client(handler, page_size=10).schedule(2030)

    assert len(requests) <= 2


@pytest.mark.parametrize("key", ["limit", "offset", "total"])
@pytest.mark.parametrize("bad_value", [None, "many", "-3"])
def test_missing_or_invalid_paging_fields_are_errors_without_the_payload(key, bad_value):
    payload = schedule_payload([make_race_row()])
    if bad_value is None:
        del payload["MRData"][key]
    else:
        payload["MRData"][key] = bad_value

    with pytest.raises(SourceResponseError) as error:
        respond_with(payload).schedule(2030)

    assert key in str(error.value)
    assert "many" not in str(error.value)


def test_factory_builds_a_client_from_settings():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=schedule_payload([]))

    settings = Settings(_env_file=None, user_agent="factory-agent")
    client = create_jolpica_client(settings, transport=httpx.MockTransport(handler))

    assert client.schedule(2030) == []
    assert seen[0].headers["User-Agent"] == "factory-agent"
    assert str(seen[0].url).startswith(f"{settings.jolpica_base_url}/2030/races/")
    windows = client._api._rate_limiter._windows
    expected = [
        (settings.jolpica_max_per_second, 1),
        (settings.jolpica_max_per_hour, 3600),
    ]
    assert [(window.max_requests, window.seconds) for window in windows] == expected
    assert client._api._source == "jolpica"
