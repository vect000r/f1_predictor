import random

from model.factories import history, quali, race, result
from predictor.ml.train_config import TrainConfig

DRIVERS = ("ada", "bo", "cy", "dee", "eli", "fay", "gus", "hal")
SEASONS = (2030, 2031, 2032, 2033)
ROUNDS = 6
CONFIG = TrainConfig(
    num_boost_round=8,
    min_boost_round=2,
    early_stopping_rounds=3,
    min_data_in_leaf=2,
    num_threads=1,
)


def team(driver):
    return f"team{DRIVERS.index(driver) // 2}"


def noisy_order(rng):
    return sorted(DRIVERS, key=lambda driver: DRIVERS.index(driver) + rng.gauss(0, 1.5))


def weekend(info, rng):
    grid = noisy_order(rng)
    finish = noisy_order(rng)
    entries = [quali(info, d, team(d), position) for position, d in enumerate(grid, start=1)]
    entries += [
        result(info, d, team(d), position, grid=grid.index(d) + 1, points=float(9 - position))
        for position, d in enumerate(finish, start=1)
    ]
    return info, entries


def seasons(years=SEASONS, rounds=ROUNDS):
    rng = random.Random(3)
    return history(
        *(weekend(race(year, number), rng) for year in years for number in range(1, rounds + 1))
    )
