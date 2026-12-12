import json
import random
from dataclasses import asdict

from model.factories import history, quali, race, result
from predictor.ml import store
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


def write_store(path, past, built_at="2034-01-01T00:00:00+00:00"):
    engine = store.create_store(path)
    columns = set(store.entries.c.keys())
    with engine.begin() as connection:
        store.insert_rows(
            connection,
            store.races,
            [{**asdict(info), "name": f"Race {info.round}"} for info in past.races],
        )
        store.insert_rows(
            connection,
            store.entries,
            [
                {name: value for name, value in asdict(entry).items() if name in columns}
                for entry in past.entries
            ],
        )
        store.write_meta(connection, {"dump_sha256": "0" * 64, "built_at": built_at})
    engine.dispose()


def write_report(directory, passed=True):
    report = {
        "step": "race",
        "test_seasons": [SEASONS[-1]],
        "objective": "lambdarank",
        "models": {"race_post": {"overall": {}}},
        "probabilities": {
            "race_pre": {"win": {"overall": {"model": {"brier": 0.1}}, "slope": 1.0}}
        },
        "championship": {"overall": {}},
        "gate": {"passed": passed, "checks": []},
    }
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "backtest.json").write_text(json.dumps(report))
