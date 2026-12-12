import zipfile
from datetime import date
from io import BytesIO

import pytest

from ml.dump_fixture import build_dump
from predictor.ml import __main__ as cli
from predictor.ml import store
from predictor.ml.dump_load import load_dump
from predictor.ml.history_source import load_history
from predictor.model.features import FEATURE_NAMES
from predictor.model.records import RaceInfo
from predictor.settings import Settings


@pytest.fixture
def store_path(tmp_path):
    path = tmp_path / "history.sqlite"
    engine = store.create_store(path)
    with engine.begin() as connection, zipfile.ZipFile(BytesIO(build_dump())) as archive:
        load_dump(archive, connection, 1996)
    engine.dispose()
    return path


def test_store_is_read_into_a_history(store_path):
    history = load_history(store_path)

    assert history.races == (RaceInfo(2030, 1, date(2030, 3, 1), "ring", True),)
    entries = {(entry.session, entry.driver_id): entry for entry in history.entries}
    assert len(entries) == 5
    race = entries[("race", "alpha")]
    assert (race.constructor_id, race.grid, race.position, race.points) == ("team", 1, 1, 25)
    assert (race.pit_stops, race.clean_median_ms) == (1, 91_000)
    qualifying = entries[("qualifying", "alpha")]
    assert (qualifying.q_best_ms, qualifying.pit_stops, qualifying.clean_median_ms) == (
        80250,
        None,
        None,
    )


def test_missing_store_is_not_created(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_history(tmp_path / "absent.sqlite")

    assert list(tmp_path.glob("*.sqlite")) == []


@pytest.mark.parametrize("mode", sorted(FEATURE_NAMES))
def test_features_command_prints_csv(store_path, capsys, mode):
    arguments = ["features", "--store", str(store_path), "--season", "2030", "--round", "1"]

    code = cli.main([*arguments, "--mode", mode], settings=Settings())

    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert lines[0] == ",".join(["driver_id", *FEATURE_NAMES[mode]])
    assert [line.split(",")[0] for line in lines[1:]] == ["alpha", "bravo"]


def test_features_command_fails_for_an_unknown_race(store_path, capsys):
    arguments = ["features", "--store", str(store_path), "--season", "2030", "--round", "9"]

    assert cli.main(arguments, settings=Settings()) == 1
    assert capsys.readouterr().out == "features failed: LookupError\n"
