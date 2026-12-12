import json

import pytest

from factories import make_circuit, make_constructor, make_driver, make_race, make_result
from ml.synthetic import DRIVERS, seasons, team
from ml.test_export import build, export, unpack
from predictor.inference.store import ModelStore, write_pointer
from predictor.model.records import History

SEASON = 2033
CUTOFF_ROUND = 3
LAST_RESULT_ROUND = 4
QUALIFIED_ROUND = 5
OPEN_ROUND = 6
TAG = "model-2034-01-01-1"
NEXT_TAG = "model-2034-02-01-2"
SIMULATIONS = 2000
METRICS = {
    "backtest": {
        "models": {
            mode: {
                "lambdarank": {
                    "races": 40,
                    "mean_abs_position_error": 2.5,
                    "spearman_mean": 0.6,
                    "winner_hit_rate": 0.4,
                    "podium_overlap": 0.55,
                }
            }
            for mode in ("race_pre", "race_post")
        },
        "probabilities": {
            mode: {
                "win": {"model": {"brier": 0.04, "log_loss": 0.15}},
                "podium": {"model": {"brier": 0.09, "log_loss": 0.3}},
            }
            for mode in ("race_pre", "race_post")
        },
    }
}


def bundle_history() -> History:
    full = seasons()
    cutoff = (SEASON, CUTOFF_ROUND)
    return History.of(
        (race for race in full.races if race.key <= cutoff),
        (entry for entry in full.entries if entry.key <= cutoff),
    )


@pytest.fixture(scope="session")
def exported_bundle(tmp_path_factory):
    root = tmp_path_factory.mktemp("serving")
    build(root, bundle_history())
    return export(root)[0]


def install(exported, model_dir, tag=TAG):
    model_dir.mkdir(exist_ok=True)
    directory = unpack(exported, model_dir / tag)
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest |= {"objective": "lambdarank", "metrics": METRICS}
    manifest_path.write_text(json.dumps(manifest))
    write_pointer(model_dir, tag)


@pytest.fixture
def model_dir(exported_bundle, tmp_path):
    directory = tmp_path / "models"
    install(exported_bundle, directory)
    return directory


@pytest.fixture
def model_client(client, model_dir):
    client.app.state.model_store = ModelStore(model_dir)
    client.app.state.settings = client.app.state.settings.model_copy(
        update={"ml_simulations": SIMULATIONS}
    )
    return client


def add_season(db, drivers=DRIVERS):
    circuit = make_circuit(db, "ring")
    teams = {name: make_constructor(db, name) for name in sorted({team(d) for d in DRIVERS})}
    people = {driver: make_driver(db, driver) for driver in drivers}
    races = {}
    for number in range(1, OPEN_ROUND + 1):
        race = make_race(db, SEASON, number, circuit=circuit)
        races[number] = race
        for position, driver in enumerate(drivers, start=1):
            constructor = teams[team(driver)] if driver in DRIVERS else teams["team0"]
            if number <= QUALIFIED_ROUND:
                make_result(db, race, "qualifying", people[driver], constructor, position)
            if number <= LAST_RESULT_ROUND:
                make_result(
                    db,
                    race,
                    "race",
                    people[driver],
                    constructor,
                    position,
                    points=max(9 - position, 0),
                    grid=position,
                    status="Finished",
                )
    return races
