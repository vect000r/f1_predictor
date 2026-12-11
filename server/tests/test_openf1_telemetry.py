import json
from pathlib import Path

import httpx
import pytest

from predictor.settings import Settings
from predictor.sources.http import SourceResponseError
from predictor.sources.openf1 import (
    OpenF1SessionType,
    create_openf1_client,
    parse_session,
    session_kind,
    session_type,
)

FIXTURES = Path(__file__).parent / "fixtures" / "openf1"
RECORDED = {9533: "practice_9533", 9531: "race_9531"}


def client_for(handler):
    return create_openf1_client(Settings(_env_file=None), httpx.MockTransport(handler))


def recorded(request):
    endpoint = request.url.path.rsplit("/", 1)[-1]
    name = RECORDED[int(request.url.params["session_key"])]
    return httpx.Response(200, content=(FIXTURES / f"{endpoint}_{name}.json").read_bytes())


@pytest.mark.parametrize("key", RECORDED)
@pytest.mark.parametrize("endpoint", ["laps", "stints", "weather", "race_control"])
def test_every_recorded_row_is_parsed(endpoint, key):
    rows = getattr(client_for(recorded), endpoint)(key)

    raw = json.loads((FIXTURES / f"{endpoint}_{RECORDED[key]}.json").read_text())
    assert len(rows) == len(raw) > 0


def test_lap_fields_come_from_the_recorded_row():
    lap = client_for(recorded).laps(9531)[0]

    assert (lap.driver_number, lap.lap_number, lap.is_pit_out_lap) == (1, 1, True)
    assert (lap.lap_duration, lap.sector_1, lap.speed_trap) == (105.448, 35.937, 298.0)
    assert lap.date_start.isoformat() == "2024-06-09T18:03:11.604000+00:00"


def test_stint_weather_and_race_control_fields():
    client = client_for(recorded)

    stint = client.stints(9531)[0]
    sample = client.weather(9531)[0]
    messages = client.race_control(9531)

    assert (stint.driver_number, stint.compound, stint.lap_start) == (4, "INTERMEDIATE", 1)
    assert (sample.rainfall, sample.air_temperature, sample.track_temperature) == (1.0, 16.3, 21.1)
    assert any(m.message == "SAFETY CAR DEPLOYED" for m in messages)


@pytest.mark.parametrize("endpoint", ["laps", "stints", "weather", "race_control"])
def test_not_found_means_no_rows(endpoint):
    client = client_for(lambda request: httpx.Response(404, json={"detail": "No results found."}))

    assert getattr(client, endpoint)(1) == []


def test_a_wrong_type_is_rejected():
    client = client_for(lambda request: httpx.Response(200, json=[{"driver_number": "one"}]))

    with pytest.raises(SourceResponseError):
        client.laps(1)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Practice 1", OpenF1SessionType.PRACTICE_1),
        ("Practice 2", OpenF1SessionType.PRACTICE_2),
        ("Practice 3", OpenF1SessionType.PRACTICE_3),
        ("Sprint Shootout", OpenF1SessionType.SPRINT_QUALIFYING),
        ("Race", OpenF1SessionType.RACE),
        ("Day 1", None),
        (None, None),
    ],
)
def test_session_types(name, expected):
    assert session_type(name) == expected


def test_practice_has_a_session_type_but_no_app_session_kind():
    session = parse_session(
        {
            "session_key": 1,
            "meeting_key": 2,
            "session_name": "Practice 2",
            "date_start": "2024-06-21T15:00:00+00:00",
            "date_end": "2024-06-21T16:00:00+00:00",
            "year": 2024,
        }
    )

    assert session.session_type == OpenF1SessionType.PRACTICE_2
    assert session.kind is None
    assert session_kind("Practice 2") is None
