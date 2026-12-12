from itertools import pairwise

import pytest

from ml.synthetic import DRIVERS, seasons
from model.factories import PARAMS, history, quali, race, result
from predictor.ml import params
from predictor.ml.labels import build_groups, relevance
from predictor.model.features import QUALI, RACE_POST, RACE_PRE

INFO = race(2030, 1)


@pytest.mark.parametrize(
    ("position", "status", "expected"),
    [
        (1, "finished", 20),
        (10, "finished", 11),
        (12, "lapped", 9),
        (20, "finished", 1),
        (23, "finished", 0),
        (3, "dnf", 0),
        (3, "dns", 0),
        (3, "dsq", 0),
        (3, "dnq", 0),
        (None, "finished", 0),
    ],
)
def test_relevance_rewards_only_classified_finishers(position, status, expected):
    assert relevance(result(INFO, "ada", position=position, status_class=status, grid=1)) == (
        expected
    )


def test_label_gain_is_monotonic_and_favours_the_top():
    gain = params.LABEL_GAIN
    steps = [higher - lower for lower, higher in pairwise(gain)]

    assert len(gain) == params.LABEL_DEPTH + 1
    assert gain[0] == 0
    assert all(step > 0 for step in steps)
    assert steps == sorted(steps)


def test_each_group_is_one_race_with_one_label_per_labelled_row():
    past = seasons()

    groups = list(build_groups(past, RACE_PRE, PARAMS))

    assert [group.key for group in groups] == [info.key for info in past.races]
    for group in groups:
        assert len(group.labels) == group.labelled.sum() == len(DRIVERS)
        assert group.X.shape[0] == len(group.driver_ids)


def test_qualifying_mode_labels_come_from_the_qualifying_order():
    group = next(iter(build_groups(seasons(), QUALI, PARAMS)))
    labels = dict(zip(group.driver_ids, group.labels, strict=True))

    assert labels == {driver: 21 - position for driver, position in group.qualifying.items()}


def test_races_without_the_target_session_form_no_group():
    first, second, third = (race(2030, number) for number in (1, 2, 3))
    past = history(
        (first, [result(first, "ada"), result(first, "bo", position=2)]),
        (second, [result(second, "ada"), result(second, "bo", position=2)]),
        (third, [quali(third, "ada"), quali(third, "bo", position=2)]),
    )

    assert [group.key for group in build_groups(past, RACE_POST, PARAMS)] == [second.key]
    assert [group.key for group in build_groups(past, QUALI, PARAMS)] == [third.key]
