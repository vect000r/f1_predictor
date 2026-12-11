from model.factories import history, race, result


def three_seasons():
    return history(
        *(
            (info, [result(info, "bravo", position=2), result(info, "alpha")])
            for info in (race(2033, 1), race(2030, 2), race(2030, 1))
        )
    )


def test_history_is_sorted_by_race_then_driver():
    past = three_seasons()

    assert [item.key for item in past.races] == [(2030, 1), (2030, 2), (2033, 1)]
    assert [entry.driver_id for entry in past.entries_for((2030, 1))] == ["alpha", "bravo"]
    assert past.entries_for((2040, 1)) == ()


def test_before_keeps_only_strictly_earlier_races():
    past = three_seasons().before(race(2030, 2))

    assert [item.key for item in past.races] == [(2030, 1)]
    assert {entry.key for entry in past.entries} == {(2030, 1)}


def test_races_in_the_era_of_a_season():
    past = three_seasons()

    assert [item.key for item in past.races_in_era(2031, [2030, 2033])] == [(2030, 1), (2030, 2)]
    assert [item.key for item in past.races_in_era(2035, [2030, 2033])] == [(2033, 1)]
