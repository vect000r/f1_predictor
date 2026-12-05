import httpx
import pytest

from predictor.sources.http import SourceResponseError
from test_jolpica_results import (
    load_fixture,
    make_client,
    make_race,
    make_row,
    respond_with,
    results_payload,
)


def make_qualifying_row(position, **overrides):
    row = make_row(position, Q1="1:30.000", Q2="1:29.000", Q3="1:28.000")
    for key in ("positionText", "points", "grid", "laps", "status"):
        del row[key]
    row.update(overrides)
    return row


def qualifying_race(rows, round_number=1):
    return make_race(round_number, rows, rows_key="QualifyingResults")


def test_round_21_qualifying_is_parsed():
    client = respond_with(load_fixture("qualifying_round_21.json"))

    rows = client.qualifying(2026, 21)

    pole = rows[0]
    assert len(rows) == 22
    assert (pole.season, pole.round, pole.position) == (2026, 21, 1)
    assert pole.driver.id == "antonelli"
    assert pole.constructor.id == "mercedes"
    assert pole.car_number == 12
    assert all(value is not None for value in (pole.q1, pole.q2, pole.q3))
    assert [row.position for row in rows] == list(range(1, 23))


def test_a_driver_with_only_q1_has_no_q2_or_q3():
    rows = respond_with(load_fixture("qualifying_round_21.json")).qualifying(2026, 21)

    eliminated = rows[-1]

    assert eliminated.q1 is not None
    assert (eliminated.q2, eliminated.q3) == (None, None)


def test_empty_session_times_become_none():
    row = make_qualifying_row(1, Q1="", Q2="1:29.000")
    del row["Q3"]
    payload = results_payload([qualifying_race([row])], total=1)

    parsed = respond_with(payload).qualifying(2030)[0]

    assert (parsed.q1, parsed.q2, parsed.q3) == (None, "1:29.000", None)


def test_qualifying_uses_the_season_and_round_paths():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        return httpx.Response(200, json=results_payload([], total=0))

    client = make_client(handler)

    assert client.qualifying(2030) == []
    assert client.qualifying(2030, 4) == []
    assert paths == ["/ergast/f1/2030/qualifying/", "/ergast/f1/2030/4/qualifying/"]


def test_an_empty_table_and_not_found_return_empty_lists():
    assert respond_with(results_payload([], total=0)).qualifying(2030, 1) == []
    assert make_client(lambda request: httpx.Response(404)).qualifying(2030) == []


def test_qualifying_pages_are_counted_by_their_qualifying_rows():
    short_page = results_payload(
        [qualifying_race([make_qualifying_row(position) for position in range(1, 4)])],
        total=12,
        limit=6,
    )

    with pytest.raises(SourceResponseError, match="don't match its limit"):
        respond_with(short_page, page_size=6).qualifying(2030)


@pytest.mark.parametrize("bad_text", [5, None, ["1"]])
def test_position_text_must_be_a_string(bad_text):
    row = make_row(1, positionText=bad_text)
    payload = results_payload([make_race(1, [row])], total=1)

    with pytest.raises(SourceResponseError, match="positionText"):
        respond_with(payload).race_results(2030)


@pytest.mark.parametrize("bad_points", ["nan", "inf", "-inf", True, False, None, "many"])
def test_points_must_be_finite_numbers(bad_points):
    row = make_row(1, points=bad_points)
    payload = results_payload([make_race(1, [row])], total=1)

    with pytest.raises(SourceResponseError, match="points"):
        respond_with(payload).race_results(2030)


def test_a_page_with_more_rows_than_its_limit_is_rejected():
    rows = [make_row(position) for position in range(1, 6)]
    payload = results_payload([make_race(1, rows)], total=12, limit=3)

    with pytest.raises(SourceResponseError, match="don't match its limit"):
        respond_with(payload, page_size=3).race_results(2030)
