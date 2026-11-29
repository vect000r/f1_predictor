from datetime import UTC, date, datetime

import pytest

from predictor.domain import SessionKind
from predictor.sources.http import SourceResponseError
from predictor.sources.jolpica import (
    JolpicaCircuit,
    JolpicaConstructor,
    JolpicaDriver,
    JolpicaSession,
    parse_circuit,
    parse_constructor,
    parse_driver,
    parse_race,
    parse_starts_at,
)


def make_race_row(**overrides):
    row = {
        "season": "2030",
        "round": "7",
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


def test_parse_race_reads_the_race_and_its_race_session():
    race = parse_race(make_race_row())

    assert (race.season, race.round, race.name) == (2030, 7, "Test Grand Prix")
    assert race.date == date(2030, 5, 4)
    assert race.circuit == JolpicaCircuit("test_circuit", "Test Circuit", "Testville", "Testland")
    assert race.starts_at == datetime(2030, 5, 4, 13, 0, tzinfo=UTC)
    assert race.sessions == (JolpicaSession(SessionKind.RACE, race.starts_at),)


def test_sprint_weekend_sessions_are_sorted_by_start_time():
    row = make_race_row(
        Qualifying={"date": "2030-05-03", "time": "14:00:00Z"},
        SprintQualifying={"date": "2030-05-03", "time": "10:30:00Z"},
        Sprint={"date": "2030-05-04", "time": "08:00:00Z"},
    )

    race = parse_race(row)

    assert [session.kind for session in race.sessions] == [
        SessionKind.SPRINT_QUALIFYING,
        SessionKind.QUALIFYING,
        SessionKind.SPRINT,
        SessionKind.RACE,
    ]
    assert race.sessions[0].starts_at == datetime(2030, 5, 3, 10, 30, tzinfo=UTC)


def test_sprint_shootout_maps_to_sprint_qualifying_and_practice_is_ignored():
    row = make_race_row(
        SprintShootout={"date": "2030-05-03", "time": "10:30:00Z"},
        FirstPractice={"date": "2030-05-03", "time": "07:30:00Z"},
        SecondPractice={"date": "2030-05-03", "time": "11:00:00Z"},
        ThirdPractice={"date": "2030-05-04", "time": "07:30:00Z"},
    )

    kinds = [session.kind for session in parse_race(row).sessions]

    assert kinds == [SessionKind.SPRINT_QUALIFYING, SessionKind.RACE]


def test_missing_time_gives_none():
    row = make_race_row(Qualifying={"date": "2030-05-03"})
    del row["time"]

    race = parse_race(row)

    assert race.starts_at is None
    assert race.date == date(2030, 5, 4)
    assert [session.starts_at for session in race.sessions] == [None, None]


def test_times_without_a_zone_are_read_as_utc():
    assert parse_starts_at({"date": "2030-05-04", "time": "13:00:00"}) == datetime(
        2030, 5, 4, 13, 0, tzinfo=UTC
    )


@pytest.mark.parametrize(
    ("path", "expected_key"),
    [
        (("raceName",), "raceName"),
        (("round",), "round"),
        (("Circuit", "circuitName"), "circuitName"),
    ],
)
def test_missing_required_key_names_the_key_and_not_the_payload(path, expected_key):
    row = make_race_row()
    holder = row
    for step in path[:-1]:
        holder = holder[step]
    del holder[path[-1]]

    with pytest.raises(SourceResponseError, match=expected_key) as error:
        parse_race(row)

    assert "Test Grand Prix" not in str(error.value)


def test_invalid_values_are_reported_without_the_payload():
    with pytest.raises(SourceResponseError, match="invalid date") as date_error:
        parse_race(make_race_row(date="not-a-date"))
    with pytest.raises(SourceResponseError, match="invalid round"):
        parse_race(make_race_row(round="seven"))

    assert "not-a-date" not in str(date_error.value)


def test_parse_circuit_allows_missing_location_details():
    circuit = parse_circuit({"circuitId": "c", "circuitName": "C", "Location": {}})

    assert circuit == JolpicaCircuit("c", "C", None, None)
    with pytest.raises(SourceResponseError, match="Location"):
        parse_circuit({"circuitId": "c", "circuitName": "C"})


def test_parse_driver_reads_every_field_and_allows_missing_optional_ones():
    driver = parse_driver(
        {
            "driverId": "max_verstappen",
            "permanentNumber": "3",
            "code": "VER",
            "givenName": "Max",
            "familyName": "Verstappen",
            "nationality": "Dutch",
            "url": "ignored",
        }
    )

    assert driver == JolpicaDriver("max_verstappen", "VER", 3, "Max", "Verstappen", "Dutch")
    assert parse_driver({"driverId": "a", "givenName": "A", "familyName": "B"}).code is None
    with pytest.raises(SourceResponseError, match="familyName"):
        parse_driver({"driverId": "a", "givenName": "A"})


def test_parse_constructor():
    constructor = parse_constructor({"constructorId": "mclaren", "name": "McLaren"})

    assert constructor == JolpicaConstructor("mclaren", "McLaren", None)
    with pytest.raises(SourceResponseError, match="constructorId"):
        parse_constructor({"name": "McLaren"})
