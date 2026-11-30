import json
from pathlib import Path

import httpx
import pytest

from predictor.sources.http import ApiClient, RateLimiter, SourceResponseError, Window
from predictor.sources.jolpica import JolpicaClient

FIXTURES = Path(__file__).parent / "fixtures" / "jolpica"
BASE_URL = "https://api.jolpi.ca/ergast/f1"


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text())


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


def respond_with(payload, page_size=100):
    return make_client(lambda request: httpx.Response(200, json=payload), page_size)


def make_row(position, **overrides):
    row = {
        "number": str(position),
        "position": str(position),
        "positionText": str(position),
        "points": "0",
        "Driver": {
            "driverId": f"driver_{position}",
            "givenName": "Test",
            "familyName": f"Driver{position}",
        },
        "Constructor": {"constructorId": "team", "name": "Team"},
        "grid": str(position),
        "laps": "50",
        "status": "Finished",
    }
    row.update(overrides)
    return row


def make_race(round_number, rows, rows_key="Results"):
    return {"season": "2030", "round": str(round_number), "raceName": "Test", rows_key: rows}


def results_payload(races, total, limit=100, offset=0):
    return {
        "MRData": {
            "limit": str(limit),
            "offset": str(offset),
            "total": str(total),
            "RaceTable": {"season": "2030", "Races": races},
        }
    }


def test_round_results_are_parsed_with_numeric_types():
    client = respond_with(load_fixture("results_round_21.json"))

    results = client.race_results(2026, 21)

    winner = results[0]
    assert len(results) == 22
    assert (winner.season, winner.round, winner.position) == (2026, 21, 1)
    assert winner.driver.id == "max_verstappen"
    assert winner.constructor.id == "red_bull"
    assert (winner.car_number, winner.grid, winner.laps) == (3, 1, 50)
    assert winner.points == 25.0
    assert isinstance(winner.points, float)
    assert results[-1].position_text == "W"


def test_sprint_results_use_the_sprint_rows():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        return httpx.Response(200, json=load_fixture("sprint_round_2.json"))

    results = make_client(handler).sprint_results(2026, 2)

    assert paths == ["/ergast/f1/2026/2/sprint/"]
    assert len(results) == 22
    assert {result.round for result in results} == {2}


def test_season_results_use_the_season_path():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        return httpx.Response(200, json=results_payload([], total=0))

    assert make_client(handler).race_results(2030) == []
    assert paths == ["/ergast/f1/2030/results/"]


def test_half_points_grid_zero_and_missing_optionals():
    pit_lane = make_row(2, points="12.5", grid="0", status="Lapped", laps="49", positionText="R")
    sparse = make_row(3)
    for key in ("number", "grid", "laps", "status"):
        del sparse[key]
    payload = results_payload([make_race(1, [pit_lane, sparse])], total=2)

    first, second = respond_with(payload).race_results(2030)

    assert (first.points, first.grid, first.position_text) == (12.5, 0, "R")
    assert (second.car_number, second.grid, second.laps, second.status) == (None, None, None, None)


def test_pages_that_split_one_race_give_one_race_in_order():
    first_page = load_fixture("results_page_0.json")
    second_page = load_fixture("results_page_30.json")
    second_page["MRData"]["total"] = "60"
    first_page["MRData"]["total"] = "60"
    pages = {0: first_page, 30: second_page}

    def handler(request):
        return httpx.Response(200, json=pages[int(request.url.params["offset"])])

    results = make_client(handler, page_size=30).race_results(2026)

    assert [result.round for result in results[:22]] == [1] * 22
    split_race = [result for result in results if result.round == 2]
    assert len(split_race) == 22
    assert [result.position for result in split_race] == list(range(1, 23))
    assert [result.round for result in results] == sorted(result.round for result in results)
    assert len({(result.round, result.driver.id) for result in results}) == len(results)


def test_an_empty_table_and_not_found_return_empty_lists():
    assert respond_with(results_payload([], total=0)).race_results(2030, 1) == []
    assert make_client(lambda request: httpx.Response(404)).sprint_results(2030) == []


def test_a_non_final_page_with_fewer_rows_than_its_limit_is_an_error():
    rows = [make_row(position) for position in range(1, 5)]
    payload = results_payload([make_race(1, rows)], total=20, limit=10)

    with pytest.raises(SourceResponseError) as error:
        respond_with(payload).race_results(2030)

    assert "don't match its limit" in str(error.value)
    assert "Driver1" not in str(error.value)


def test_a_final_short_page_is_accepted():
    pages = {
        0: results_payload(
            [make_race(1, [make_row(position) for position in range(1, 7)])],
            total=9,
            limit=6,
        ),
        6: results_payload(
            [make_race(1, [make_row(position) for position in range(7, 10)])],
            total=9,
            limit=6,
            offset=6,
        ),
    }

    def handler(request):
        return httpx.Response(200, json=pages[int(request.url.params["offset"])])

    results = make_client(handler, page_size=6).race_results(2030)

    assert [result.position for result in results] == list(range(1, 10))


def test_rows_are_counted_across_races_on_a_page():
    races = [
        make_race(1, [make_row(position) for position in range(1, 4)]),
        make_race(2, [make_row(position) for position in range(1, 4)]),
    ]
    payload = results_payload(races, total=12, limit=6)
    calls = []

    def handler(request):
        calls.append(int(request.url.params["offset"]))
        offset = calls[-1]
        page = payload if offset == 0 else results_payload(races, total=12, limit=6, offset=6)
        return httpx.Response(200, json=page)

    results = make_client(handler, page_size=6).race_results(2030)

    assert calls == [0, 6]
    assert len(results) == 12
    assert len({(result.round, result.position) for result in results}) == 6


@pytest.mark.parametrize(
    "broken_row",
    [
        {**make_row(1), "Driver": "somebody"},
        {**make_row(1), "points": "many"},
        {**make_row(1), "Constructor": ["team"]},
        "not a row",
    ],
)
def test_malformed_result_rows_become_source_response_errors(broken_row):
    payload = results_payload([make_race(1, [broken_row])], total=1)

    with pytest.raises(SourceResponseError) as error:
        respond_with(payload).race_results(2030)

    assert error.value.source == "jolpica"
    assert "somebody" not in str(error.value)


def test_a_race_without_result_rows_is_an_error():
    payload = results_payload([{"season": "2030", "round": "1"}], total=1)

    with pytest.raises(SourceResponseError):
        respond_with(payload).race_results(2030)
