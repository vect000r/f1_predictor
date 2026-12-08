import httpx
import pytest

from predictor.sources.http import SourceResponseError
from test_jolpica_results import load_fixture, make_client, respond_with, results_payload


def standings_list(rows_key, rows, round_number=1):
    return {"season": "2030", "round": str(round_number), rows_key: rows}


def standings_payload(lists, total, limit=100):
    payload = results_payload([], total=total, limit=limit)
    payload["MRData"]["StandingsTable"] = {"StandingsLists": lists}
    return payload


def driver_row(position, **overrides):
    row = {
        "position": str(position),
        "positionText": str(position),
        "points": "10.5",
        "wins": "1",
        "Driver": {"driverId": f"driver_{position}", "givenName": "Test", "familyName": "Driver"},
        "Constructors": [{"constructorId": "team_a", "name": "Team A"}],
    }
    row.update(overrides)
    return row


def constructor_row(position, **overrides):
    row = {
        "position": str(position),
        "positionText": str(position),
        "points": "20",
        "wins": "2",
        "Constructor": {"constructorId": f"team_{position}", "name": "Team"},
    }
    row.update(overrides)
    return row


def test_round_21_driver_standings_are_parsed():
    client = respond_with(load_fixture("driver_standings_round_21.json"))

    rows = client.driver_standings(2026, 21)

    leader = rows[0]
    assert len(rows) == 25
    assert (leader.season, leader.round, leader.position) == (2026, 21, 1)
    assert leader.driver.id == "antonelli"
    assert leader.constructor.id == "mercedes"
    assert isinstance(leader.points, float)
    assert isinstance(leader.wins, int)
    assert [row.position for row in rows] == list(range(1, 26))


def test_round_21_constructor_standings_are_parsed():
    client = respond_with(load_fixture("constructor_standings_round_21.json"))

    rows = client.constructor_standings(2026, 21)

    leader = rows[0]
    assert len(rows) == 11
    assert (leader.season, leader.round, leader.position) == (2026, 21, 1)
    assert leader.constructor.id == "mercedes"
    assert leader.constructor.name == "Mercedes"
    assert (leader.points, leader.wins) == (666.0, 12)


def test_the_last_constructor_of_a_driver_is_used():
    row = driver_row(
        1,
        Constructors=[
            {"constructorId": "team_a", "name": "Team A"},
            {"constructorId": "team_b", "name": "Team B"},
        ],
    )
    payload = standings_payload([standings_list("DriverStandings", [row])], total=1)

    parsed = respond_with(payload).driver_standings(2030, 1)

    assert parsed[0].constructor.id == "team_b"


@pytest.mark.parametrize("constructors", [[], None])
def test_a_driver_without_constructors_has_none(constructors):
    row = driver_row(1, Constructors=constructors)
    payload = standings_payload([standings_list("DriverStandings", [row])], total=1)

    assert respond_with(payload).driver_standings(2030, 1)[0].constructor is None


def test_a_missing_position_gives_none():
    driver = driver_row(1, positionText="-")
    del driver["position"]
    constructor = constructor_row(1, positionText="-")
    del constructor["position"]
    drivers = standings_payload([standings_list("DriverStandings", [driver])], total=1)
    constructors = standings_payload([standings_list("ConstructorStandings", [constructor])], 1)

    assert respond_with(drivers).driver_standings(2030, 1)[0].position is None
    assert respond_with(constructors).constructor_standings(2030, 1)[0].position is None


def test_standings_use_the_season_and_round_paths():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        return httpx.Response(200, json=standings_payload([], total=0))

    client = make_client(handler)

    assert client.driver_standings(2030, 4) == []
    assert client.constructor_standings(2030, 4) == []
    assert paths == [
        "/ergast/f1/2030/4/driverstandings/",
        "/ergast/f1/2030/4/constructorstandings/",
    ]


def test_an_empty_table_and_not_found_return_empty_lists():
    empty = standings_payload([], total=0)

    assert respond_with(empty).driver_standings(2030, 1) == []
    assert respond_with(empty).constructor_standings(2030, 1) == []
    assert make_client(lambda request: httpx.Response(404)).driver_standings(2030, 1) == []
    assert make_client(lambda request: httpx.Response(404)).constructor_standings(2030, 1) == []


def test_pages_are_counted_by_their_standings_rows():
    rows = [driver_row(position) for position in range(1, 4)]
    short_page = standings_payload([standings_list("DriverStandings", rows)], total=12, limit=6)

    with pytest.raises(SourceResponseError, match="don't match its limit"):
        respond_with(short_page, page_size=6).driver_standings(2030, 1)


@pytest.mark.parametrize("bad_value", ["nan", "inf", True, None, "many"])
def test_points_must_be_finite_numbers(bad_value):
    row = constructor_row(1, points=bad_value)
    payload = standings_payload([standings_list("ConstructorStandings", [row])], total=1)

    with pytest.raises(SourceResponseError, match="points"):
        respond_with(payload).constructor_standings(2030, 1)


@pytest.mark.parametrize("bad_wins", ["many", None])
def test_wins_must_be_integers(bad_wins):
    row = driver_row(1, wins=bad_wins)
    payload = standings_payload([standings_list("DriverStandings", [row])], total=1)

    with pytest.raises(SourceResponseError, match="wins"):
        respond_with(payload).driver_standings(2030, 1)
