import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from predictor.ml import store
from predictor.ml.topup import classify_result, top_up, topup_start
from predictor.sources.http import ApiClient, RateLimiter, Window
from predictor.sources.jolpica import JolpicaClient

FIXTURES = Path(__file__).parents[1] / "fixtures" / "jolpica"


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text())


def make_client(handler):
    api = ApiClient(
        source="jolpica",
        base_url="https://api.jolpi.ca/ergast/f1",
        user_agent="test-agent",
        timeout=5,
        max_attempts=1,
        rate_limiter=RateLimiter([Window(1000, 1)]),
        transport=httpx.MockTransport(handler),
    )
    return JolpicaClient(api)


def race(round_number, day, sprint=False):
    data = {
        "season": "2030",
        "round": str(round_number),
        "raceName": f"Prix {round_number}",
        "date": day,
        "Circuit": {"circuitId": "ring", "circuitName": "Ring", "Location": {}},
    }
    if sprint:
        data["Sprint"] = {"date": day}
    return data


def page(races, total=None):
    count = len(races) if total is None else total
    return {
        "MRData": {
            "limit": "100",
            "offset": "0",
            "total": str(count),
            "RaceTable": {"Races": races},
        }
    }


def rows_payload(round_number, key, rows):
    return page([{"season": "2030", "round": str(round_number), key: rows}], total=len(rows))


def person(driver_id):
    return {
        "Driver": {
            "driverId": driver_id,
            "givenName": "Test",
            "familyName": driver_id.title(),
            "dateOfBirth": "2001-02-03",
        },
        "Constructor": {"constructorId": "team", "name": "Team"},
    }


def result(driver_id, position, status="Finished"):
    return person(driver_id) | {
        "number": "7",
        "position": str(position),
        "positionText": str(position),
        "grid": "2",
        "points": "25",
        "laps": "3",
        "status": status,
    }


def api(requests=None, schedule=None):
    schedule = schedule or [
        race(1, "2030-02-01"),
        race(2, "2030-03-25", sprint=True),
        race(3, "2030-04-20"),
    ]
    responses = {
        "2030/races/": page(schedule),
        "2030/2/qualifying/": rows_payload(
            2,
            "QualifyingResults",
            [person("alpha") | {"position": "1", "Q1": "1:21.000", "Q2": "1:20.500", "Q3": ""}],
        ),
        "2030/2/sprint/": rows_payload(2, "SprintResults", [result("alpha", 2, "Lapped")]),
        "2030/2/results/": rows_payload(2, "Results", [result("alpha", 1)]),
        "2030/2/pitstops/": rows_payload(
            2, "PitStops", [{"driverId": "alpha", "lap": "2", "stop": "1", "duration": "22.5"}]
        ),
        "2030/2/laps/": rows_payload(
            2,
            "Laps",
            [
                {"number": str(number), "Timings": [{"driverId": "alpha", "time": "1:30.000"}]}
                for number in (1, 2, 3)
            ],
        ),
    }
    responses["2030/2/laps/"]["MRData"]["total"] = "3"

    def handle(request):
        path = request.url.path.removeprefix("/ergast/f1/")
        if requests is not None:
            requests.append(path)
        return httpx.Response(200, json=responses.get(path, page([])))

    return make_client(handle)


def snapshot(engine):
    with engine.connect() as connection:
        return {
            table.name: sorted(connection.execute(select(table)).all(), key=repr)
            for table in store.metadata.sorted_tables
        }


@pytest.mark.parametrize(
    ("today", "dumped", "expected"),
    [
        (date(2030, 4, 1), date(2030, 3, 30), date(2030, 3, 18)),
        (date(2030, 4, 1), date(2030, 2, 1), date(2030, 2, 1)),
    ],
)
def test_window_starts_at_the_earlier_of_dump_date_and_two_weeks_ago(today, dumped, expected):
    assert topup_start(today, dumped) == expected


def test_only_races_in_the_window_are_fetched(tmp_path):
    engine = store.create_store(tmp_path / "history.sqlite")
    requests = []

    with engine.begin() as connection:
        until = top_up(api(requests), connection, date(2030, 3, 20), date(2030, 4, 1))

    assert until == date(2030, 3, 25)
    assert [path for path in requests if path != "2030/races/"] == [
        f"2030/2/{name}/" for name in ("qualifying", "sprint", "results", "pitstops", "laps")
    ]


def test_race_is_stored_and_a_second_run_changes_nothing(tmp_path):
    engine = store.create_store(tmp_path / "history.sqlite")

    with engine.begin() as connection:
        top_up(api(), connection, date(2030, 3, 20), date(2030, 4, 1))
    first = snapshot(engine)
    with engine.begin() as connection:
        top_up(api(), connection, date(2030, 3, 20), date(2030, 4, 1))

    assert snapshot(engine) == first
    entries = {row.session: row for row in first["h_entries"]}
    assert entries["qualifying"].q_best_ms == 80500
    assert entries["sprint"].status_class == "lapped"
    assert entries["race"].status_class == "finished"
    assert first["h_races"][0].has_sprint is True
    assert first["h_drivers"][0].date_of_birth == date(2001, 2, 3)
    assert first["h_pit_stats"][0].total_ms == 22500
    assert (first["h_lap_stats"][0].laps, first["h_lap_stats"][0].clean_median_ms) == (3, None)


def test_race_without_any_results_is_not_stored(tmp_path):
    engine = store.create_store(tmp_path / "history.sqlite")

    with engine.begin() as connection:
        until = top_up(api(), connection, date(2030, 4, 15), date(2030, 4, 30))

    assert until is None
    assert snapshot(engine)["h_races"] == []


@pytest.mark.parametrize(
    ("position_text", "status", "expected"),
    [
        ("1", "Finished", "finished"),
        ("12", "Lapped", "lapped"),
        ("12", "+1 Lap", "lapped"),
        ("17", "Retired", "dnf"),
        ("R", "Retired", "dnf"),
        ("R", "Did not start", "dns"),
        ("W", "Withdrew", "dns"),
        ("D", "Disqualified", "dsq"),
        ("E", "Excluded", "dsq"),
        ("F", "Did not qualify", "dnq"),
        ("N", None, "dnf"),
    ],
)
def test_api_status_classes(position_text, status, expected):
    assert classify_result(position_text, status) == expected


def test_recorded_pit_stops_are_parsed():
    client = make_client(
        lambda request: httpx.Response(200, json=load_fixture("pitstops_round_21.json"))
    )

    stops = client.pit_stops(2026, 21)

    assert len(stops) == 23
    first = stops[0]
    assert (first.season, first.round, first.driver_id) == (2026, 21, "rafael_camara")
    assert (first.lap, first.stop, first.duration) == (18, 1, "27.768")


def test_recorded_laps_are_paginated_by_timing_count():
    recorded = load_fixture("laps_round_21_page_0.json")
    offsets = []

    def handle(request):
        offset = int(request.url.params["offset"])
        offsets.append(offset)
        payload = json.loads(json.dumps(recorded))
        payload["MRData"] |= {"offset": str(offset), "total": "200"}
        return httpx.Response(200, json=payload)

    timings = make_client(handle).laps(2026, 21)

    assert offsets == [0, 100]
    assert len(timings) == 200
    first = timings[0]
    assert (first.driver_id, first.lap, first.time) == ("max_verstappen", 1, "1:42.815")
