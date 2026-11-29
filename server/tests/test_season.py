import datetime as dt

import pytest

from factories import make_constructor, make_driver, make_race, make_result
from predictor.domain import SessionKind
from predictor.season import NextEvent, StatusInfo, race_status, resolve_status

MIN_SEASON = 2031
LATER_SEASON = 2032
LATEST_SEASON = 2033
RACE_START = dt.datetime(2032, 5, 10, 13, 0, tzinfo=dt.UTC)
QUALIFYING_START = RACE_START - dt.timedelta(days=1, hours=-1)
NOW = dt.datetime(2032, 6, 1, 12, 0, tzinfo=dt.UTC)
DAY = dt.timedelta(days=1)


@pytest.fixture
def participants(db):
    return make_driver(db), make_constructor(db)


def weekend(db, participants, season, round_number, starts_at, completed=False, **extra):
    race = make_race(db, season, round_number, starts_at=starts_at, **extra)
    if completed:
        driver, team = participants
        make_result(db, race, "race", driver, team, 1, points=25)
        db.expire_all()
    return race


def status_of(db, now=NOW, min_season=MIN_SEASON):
    return resolve_status(db, now, min_season)


def test_a_cancelled_race_is_cancelled_even_with_results(db, participants):
    race = weekend(db, participants, LATER_SEASON, 1, RACE_START, completed=True, cancelled=True)

    assert race_status(race, NOW) == "cancelled"


def test_a_race_with_a_race_result_is_completed(db, participants):
    race = weekend(db, participants, LATER_SEASON, 1, RACE_START, completed=True)

    assert race_status(race, RACE_START - 10 * DAY) == "completed"


def test_a_qualifying_result_alone_does_not_complete_a_race(db, participants):
    race = make_race(db, LATER_SEASON, 1, starts_at=RACE_START)
    driver, team = participants
    make_result(db, race, "qualifying", driver, team, 1)
    db.expire_all()

    assert race_status(race, RACE_START + DAY) == "in_progress"


def test_a_race_is_in_progress_from_its_earliest_session_start(db, participants):
    race = weekend(db, participants, LATER_SEASON, 1, RACE_START)

    assert race_status(race, QUALIFYING_START - dt.timedelta(seconds=1)) == "upcoming"
    assert race_status(race, QUALIFYING_START) == "in_progress"
    assert race_status(race, RACE_START + DAY) == "in_progress"


def test_a_race_without_session_times_is_upcoming(db, participants):
    race = weekend(db, participants, LATER_SEASON, 1, None)

    assert race_status(race, NOW) == "upcoming"


def test_an_empty_database_is_pre_season_without_a_season(db):
    assert status_of(db) == StatusInfo("pre_season", None, None, None, None)


def test_a_season_with_completed_and_open_races_is_in_season(db, participants):
    weekend(db, participants, LATER_SEASON, 1, RACE_START - 20 * DAY, completed=True)
    weekend(db, participants, LATER_SEASON, 2, RACE_START - 10 * DAY, completed=True)
    weekend(db, participants, LATER_SEASON, 3, RACE_START + 30 * DAY)

    status = status_of(db)

    assert (status.phase, status.season, status.standings_season) == (
        "in_season",
        LATER_SEASON,
        LATER_SEASON,
    )
    assert status.latest_completed_round == 2


def test_a_season_with_every_race_completed_is_off_season(db, participants):
    weekend(db, participants, LATER_SEASON, 1, RACE_START - 20 * DAY, completed=True)
    weekend(db, participants, LATER_SEASON, 2, RACE_START - 10 * DAY, completed=True)
    weekend(db, participants, LATER_SEASON, 3, RACE_START, cancelled=True)

    status = status_of(db)

    assert (status.phase, status.season, status.standings_season) == (
        "off_season",
        LATER_SEASON,
        LATER_SEASON,
    )
    assert status.latest_completed_round == 2


def test_a_season_without_completed_races_is_pre_season_with_earlier_standings(db, participants):
    weekend(db, participants, MIN_SEASON, 1, RACE_START - 400 * DAY, completed=True)
    weekend(db, participants, LATER_SEASON, 1, RACE_START - 30 * DAY)
    weekend(db, participants, LATEST_SEASON, 1, RACE_START + 300 * DAY)

    status = status_of(db)

    assert (status.phase, status.season, status.standings_season) == (
        "pre_season",
        LATEST_SEASON,
        MIN_SEASON,
    )
    assert status.latest_completed_round is None


def test_pre_season_standings_come_from_the_latest_earlier_season_with_a_result(db, participants):
    weekend(db, participants, MIN_SEASON, 1, RACE_START - 400 * DAY, completed=True)
    weekend(db, participants, LATER_SEASON, 1, RACE_START - 30 * DAY, completed=True)
    weekend(db, participants, LATEST_SEASON, 1, RACE_START + 300 * DAY)

    assert status_of(db).standings_season == LATER_SEASON


def test_pre_season_without_an_earlier_season_has_no_standings_season(db, participants):
    weekend(db, participants, LATER_SEASON, 1, RACE_START + 30 * DAY)

    status = status_of(db)

    assert (status.phase, status.season, status.standings_season) == (
        "pre_season",
        LATER_SEASON,
        None,
    )
    assert status.latest_completed_round is None


def test_results_of_other_sessions_do_not_complete_a_race_for_the_phase(db, participants):
    race = weekend(
        db,
        participants,
        LATER_SEASON,
        1,
        RACE_START - 10 * DAY,
        kinds=("qualifying", "sprint", "race"),
    )
    driver, team = participants
    make_result(db, race, "qualifying", driver, team, 1)
    make_result(db, race, "sprint", driver, team, 1, points=8)

    status = status_of(db)

    assert (status.phase, status.latest_completed_round) == ("pre_season", None)


def test_a_season_with_only_cancelled_races_is_not_the_display_season(db, participants):
    weekend(db, participants, LATER_SEASON, 1, RACE_START - 10 * DAY, completed=True)
    weekend(db, participants, LATEST_SEASON, 1, RACE_START + 300 * DAY, cancelled=True)

    status = status_of(db)

    assert (status.phase, status.season) == ("off_season", LATER_SEASON)


def test_seasons_before_the_minimum_are_ignored(db, participants):
    weekend(db, participants, MIN_SEASON - 1, 1, RACE_START - 800 * DAY, completed=True)
    weekend(db, participants, MIN_SEASON - 1, 2, RACE_START + 30 * DAY)

    assert status_of(db) == StatusInfo("pre_season", None, None, None, None)

    weekend(db, participants, LATER_SEASON, 1, RACE_START + 300 * DAY)

    status = status_of(db)

    assert (status.season, status.standings_season) == (LATER_SEASON, None)


def test_the_next_event_is_the_earliest_future_session_across_seasons(db, participants):
    weekend(db, participants, LATER_SEASON, 9, NOW + 40 * DAY)
    weekend(db, participants, LATEST_SEASON, 1, NOW + 3 * DAY)

    expected_start = NOW + 3 * DAY - dt.timedelta(days=1, hours=-1)

    assert status_of(db).next_event == NextEvent(
        LATEST_SEASON, 1, "Round 1 Grand Prix", SessionKind.QUALIFYING, expected_start
    )


def test_the_next_event_skips_past_sessions_and_cancelled_races(db, participants):
    weekend(db, participants, LATER_SEASON, 1, NOW - 20 * DAY, completed=True)
    weekend(db, participants, LATER_SEASON, 2, NOW + dt.timedelta(minutes=30), cancelled=True)
    weekend(db, participants, LATER_SEASON, 3, NOW + 10 * DAY)

    next_event = status_of(db).next_event

    assert (next_event.season, next_event.round) == (LATER_SEASON, 3)


def test_a_session_starting_exactly_now_is_not_the_next_event(db, participants):
    weekend(db, participants, LATER_SEASON, 1, NOW, kinds=("race",))

    assert status_of(db).next_event is None
    assert status_of(db, now=NOW - dt.timedelta(seconds=1)).next_event.session is SessionKind.RACE


def test_the_next_event_ignores_seasons_before_the_minimum(db, participants):
    weekend(db, participants, MIN_SEASON - 1, 1, NOW + 5 * DAY)

    assert status_of(db).next_event is None


def test_the_next_event_is_none_when_nothing_is_ahead(db, participants):
    weekend(db, participants, LATER_SEASON, 1, NOW - 30 * DAY, completed=True)

    assert status_of(db).next_event is None
