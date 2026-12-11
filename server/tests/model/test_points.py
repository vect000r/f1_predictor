from model.factories import history, race, result, sprint
from predictor.model.points import derive_points

TABLE = (9.0, 6.0, 4.0, 0.0)


def weekend(info, points=TABLE, extra=0.0):
    entries = [
        result(info, f"d{i}", position=i, points=value + (extra if i == 2 else 0))
        for i, value in enumerate(points, start=1)
    ]
    return info, entries


def test_most_common_points_per_position_ignore_a_bonus_point():
    first, second, third = (race(2030, number) for number in (1, 2, 3))

    scheme = derive_points(history(weekend(first, extra=1), weekend(second), weekend(third)))

    assert scheme.race == (9.0, 6.0, 4.0)
    assert scheme.sprint == ()


def test_only_the_latest_season_counts():
    old, new = race(2030, 1), race(2031, 1)

    scheme = derive_points(history(weekend(old, (50.0, 40.0)), weekend(new)))

    assert scheme.race == (9.0, 6.0, 4.0)


def test_sprint_points_come_from_the_latest_season_with_a_sprint():
    old, new = race(2030, 1), race(2031, 1)
    sprints = [sprint(old, "d1", position=1, points=3.0), sprint(old, "d2", position=2, points=2.0)]

    scheme = derive_points(history((old, sprints), weekend(new)))

    assert scheme.sprint == (3.0, 2.0)


def test_unclassified_entries_do_not_define_points():
    info = race(2030, 1)
    entries = [
        result(info, "a", position=1, points=9.0),
        result(info, "b", position=2, points=0.0, status_class="dsq"),
    ]

    assert derive_points(history((info, entries))).race == (9.0,)
