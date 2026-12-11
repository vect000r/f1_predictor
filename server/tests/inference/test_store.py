import datetime as dt
import subprocess
import sys

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from model_bundles import bundle_files, manifest_data, write_bundle
from predictor.inference.store import POINTER_NAME, ModelStore, write_pointer
from predictor.model.bundle import MODEL_NAMES, BundleError, validate_manifest

TAG = "model-2030-03-04-1"
NEXT_TAG = "model-2030-03-05-2"


def install(model_dir, tag, **overrides):
    write_bundle(model_dir / tag, **overrides)
    write_pointer(model_dir, tag)


def test_lightgbm_imports_in_a_fresh_interpreter():
    subprocess.run([sys.executable, "-c", "import lightgbm"], check=True)


def test_store_without_a_bundle_has_no_model(tmp_path):
    assert ModelStore(tmp_path / "missing").current() is None


def test_store_loads_the_current_bundle(tmp_path):
    install(tmp_path, TAG)

    model = ModelStore(tmp_path).current()

    assert model.tag == TAG
    assert set(model.boosters) == set(MODEL_NAMES)
    assert model.boosters["race_pre"].num_feature() == 3
    assert model.manifest.created_at == dt.datetime(2030, 3, 4, 5, 6, 7, tzinfo=dt.UTC)
    assert model.manifest.data_cutoff.date == dt.date(2029, 12, 1)
    with pytest.raises(TypeError):
        model.boosters["race_pre"] = None


def test_history_url_opens_the_database_read_only(tmp_path):
    model_dir = tmp_path / "with space?"
    install(model_dir, TAG)
    engine = create_engine(ModelStore(model_dir).current().history_url)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT round FROM race")).scalar_one() == 1
        with pytest.raises(OperationalError):
            connection.execute(text("DELETE FROM race"))
    engine.dispose()


def test_store_swaps_when_the_pointer_changes_and_keeps_old_references(tmp_path):
    install(tmp_path, TAG)
    store = ModelStore(tmp_path)
    first = store.current()

    assert store.current() is first
    install(tmp_path, NEXT_TAG)

    assert store.current().tag == NEXT_TAG
    assert first.tag == TAG


def test_write_pointer_replaces_the_file_and_leaves_no_staging_file(tmp_path):
    write_pointer(tmp_path, TAG)
    write_pointer(tmp_path, NEXT_TAG)

    assert [child.name for child in tmp_path.iterdir()] == [POINTER_NAME]
    assert NEXT_TAG in (tmp_path / POINTER_NAME).read_text()


@pytest.mark.parametrize(
    "pointer",
    ["not json", "[]", "{}", '{"tag": "../outside"}', '{"tag": "model-missing"}'],
)
def test_store_survives_a_corrupt_pointer(tmp_path, pointer):
    (tmp_path / POINTER_NAME).write_text(pointer)

    assert ModelStore(tmp_path).current() is None


def test_store_keeps_the_loaded_model_when_the_new_pointer_is_broken(tmp_path):
    install(tmp_path, TAG)
    store = ModelStore(tmp_path)
    store.current()

    (tmp_path / POINTER_NAME).write_text("broken")

    assert store.current().tag == TAG


def test_store_rejects_an_unreadable_booster(tmp_path):
    write_bundle(tmp_path / TAG, bundle_files(**{"dnf.txt": b"not a model"}))
    write_pointer(tmp_path, TAG)

    assert ModelStore(tmp_path).current() is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"format": 2},
        {"feature_schema": 999},
        {"objective": "regression"},
        {"created_at": "yesterday"},
        {"created_at": "2030-03-04T05:06:07"},
        {"data_cutoff": {"season": 2029, "round": 22, "date": "soon"}},
        {"models": {"race_pre": "race_pre.txt"}},
        {"files": {"../x": "0"}},
        {"files": {}},
        {"git_sha": None},
    ],
)
def test_validate_manifest_rejects_bad_fields(overrides):
    with pytest.raises(BundleError):
        validate_manifest(manifest_data(bundle_files(), **overrides))
