from datetime import UTC, datetime, timedelta

import pytest

from predictor.domain import SessionKind
from predictor.sync.plan import (
    RaceView,
    SessionView,
    SyncTask,
    TaskKind,
    TaskState,
    plan_tasks,
)

DURATIONS = {
    SessionKind.QUALIFYING: timedelta(hours=1),
    SessionKind.SPRINT: timedelta(hours=1),
    SessionKind.RACE: timedelta(hours=2),
}
MIN_SEASON = 2031
RACE_START = datetime(2031, 3, 16, 14, 0, tzinfo=UTC)
RACE_END = RACE_START + DURATIONS[SessionKind.RACE]


def race(season=2031, round_number=1, start=RACE_START, results=True, cancelled=False, extra=()):
    sessions = (SessionView(SessionKind.RACE, start, results), *extra)
    return RaceView(season, round_number, cancelled, sessions)


def settled(now):
    return {"schedule:current": TaskState(now, now), "full:2031": TaskState(now, now)}


def plan(now, races, states=None, **extra_states):
    all_states = settled(now) if states is None else states
    return plan_tasks(now, races, {**all_states, **extra_states}, MIN_SEASON, DURATIONS)


def keys(tasks, kind=None):
    return [task.key for task in tasks if kind is None or task.kind == kind]


def attempted(at, success=None):
    return TaskState(at, success)


def test_empty_input_plans_only_the_current_schedule():
    assert keys(plan_tasks(RACE_END, [], {}, MIN_SEASON, DURATIONS)) == ["schedule:current"]


def test_naive_now_raises():
    with pytest.raises(ValueError):
        plan_tasks(datetime(2031, 3, 16), [], {}, MIN_SEASON, DURATIONS)


def test_known_season_without_full_success_plans_a_full_sync():
    now = RACE_START - timedelta(days=3)

    assert keys(plan(now, [race(results=False)], {"schedule:current": TaskState(now, now)})) == [
        "full:2031"
    ]


def test_gap_seasons_get_a_schedule_and_old_seasons_are_ignored():
    now = RACE_END
    races = [race(2030, 1, RACE_START - timedelta(days=365)), race(2031), race(2033, 1)]
    states = {"schedule:current": TaskState(now, now)}

    assert keys(plan(now, races, states)) == [
        "schedule:2032",
        "full:2031",
        "full:2033",
    ]


@pytest.mark.parametrize(
    ("after_end", "attempt_after_end", "due"),
    [
        (timedelta(minutes=59), None, False),
        (timedelta(hours=1), None, True),
        (timedelta(hours=2), timedelta(minutes=65), False),
        (timedelta(hours=3), timedelta(minutes=65), True),
        (timedelta(hours=10), timedelta(minutes=185), False),
        (timedelta(hours=14), timedelta(minutes=185), True),
        (timedelta(hours=72, seconds=1), None, False),
    ],
)
def test_checkpoints_for_a_session_with_results(after_end, attempt_after_end, due):
    now = RACE_END + after_end
    state = None if attempt_after_end is None else attempted(RACE_END + attempt_after_end)

    tasks = plan(now, [race()], **{"session:2031:1:race": state or TaskState()})

    assert (keys(tasks, TaskKind.SESSION_RESULTS) == ["session:2031:1:race"]) is due


def test_next_day_checkpoint_is_the_same_morning_when_the_session_ends_before_six():
    early_start = datetime(2031, 3, 16, 0, 0, tzinfo=UTC)
    early_end = early_start + DURATIONS[SessionKind.RACE]
    state = {"session:2031:1:race": attempted(early_end + timedelta(hours=3, minutes=5))}
    before_morning = datetime(2031, 3, 16, 5, 59, tzinfo=UTC)
    morning = datetime(2031, 3, 16, 6, 0, tzinfo=UTC)

    early_race = race(start=early_start)

    assert not keys(plan(before_morning, [early_race], **state), TaskKind.SESSION_RESULTS)
    assert keys(plan(morning, [early_race], **state), TaskKind.SESSION_RESULTS)


@pytest.mark.parametrize(
    ("after_attempt", "due"), [(timedelta(minutes=59), False), (timedelta(hours=1), True)]
)
def test_missing_results_are_retried_hourly_inside_the_window(after_attempt, due):
    first_attempt = RACE_END + timedelta(hours=1)
    state = {"session:2031:1:race": attempted(first_attempt)}

    tasks = plan(first_attempt + after_attempt, [race(results=False)], **state)

    assert (keys(tasks, TaskKind.SESSION_RESULTS) == ["session:2031:1:race"]) is due


def test_race_and_sprint_get_session_and_standings_tasks_but_qualifying_does_not():
    now = RACE_END + timedelta(hours=1)
    sprint_start = RACE_START - timedelta(days=1)
    qualifying_start = RACE_START - timedelta(days=1, hours=4)
    extra = (
        SessionView(SessionKind.SPRINT, sprint_start, True),
        SessionView(SessionKind.QUALIFYING, qualifying_start, True),
    )

    tasks = plan(now, [race(extra=extra)])

    assert sorted(keys(tasks, TaskKind.SESSION_RESULTS)) == [
        "session:2031:1:qualifying",
        "session:2031:1:race",
        "session:2031:1:sprint",
    ]
    assert keys(tasks, TaskKind.STANDINGS) == ["standings:2031:1"]
    assert (
        SyncTask("session:2031:1:race", TaskKind.SESSION_RESULTS, 2031, 1, SessionKind.RACE)
        in tasks
    )


def test_qualifying_alone_has_no_standings_task():
    qualifying = SessionView(SessionKind.QUALIFYING, RACE_START, False)
    upcoming = RaceView(2031, 1, False, (qualifying,))

    tasks = plan(RACE_END, [upcoming])

    assert keys(tasks) == ["session:2031:1:qualifying"]


@pytest.mark.parametrize(
    ("season_active", "age", "due"),
    [
        (True, timedelta(hours=23), False),
        (True, timedelta(hours=24), True),
        (False, timedelta(days=6), False),
        (False, timedelta(days=7), True),
    ],
)
def test_schedule_refresh_interval_depends_on_the_season_state(season_active, age, due):
    now = RACE_END + timedelta(days=30)
    races = [race(start=RACE_START)]
    if season_active:
        races.append(race(round_number=2, start=now + timedelta(days=7), results=False))

    tasks = plan(now, races, **{"schedule:current": TaskState(now, now - age)})

    assert ("schedule:current" in keys(tasks)) is due


def test_rollover_from_an_off_season_to_a_new_season():
    now = RACE_END + timedelta(days=40)
    old_season = [race()]
    weekly = {"schedule:current": TaskState(now, now - timedelta(days=6))}
    daily = {"schedule:current": TaskState(now, now - timedelta(hours=25))}
    new_season = [*old_season, race(2032, 1, now + timedelta(days=100), results=False)]

    assert keys(plan(now, old_season, {**settled(now), **weekly})) == []
    assert keys(plan(now, new_season, {**settled(now), **daily})) == [
        "schedule:current",
        "full:2032",
    ]


def test_cancelled_races_and_sessions_without_a_start_time_plan_nothing():
    now = RACE_END + timedelta(hours=1)
    unscheduled = RaceView(2031, 2, False, (SessionView(SessionKind.RACE, None, False),))

    assert plan(now, [race(cancelled=True), unscheduled]) == []
