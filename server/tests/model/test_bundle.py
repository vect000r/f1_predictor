import json

import pytest

from model_bundles import bundle_files, manifest_data, write_bundle
from predictor.inference.releases import verify_files
from predictor.model.bundle import BundleError, read_manifest, write_manifest


def test_written_manifest_reads_back(tmp_path):
    path = tmp_path / "manifest.json"
    data = manifest_data(bundle_files(), bundle_sha256="ab", bundle_bytes=2)

    written = write_manifest(path, data)

    assert read_manifest(path) == written
    assert json.loads(path.read_text()) == data


@pytest.mark.parametrize(
    "field",
    ["git_sha", "data_cutoff", "objective", "models", "calibration", "files", "licence"],
)
def test_manifest_with_a_missing_field_is_not_written(tmp_path, field):
    data = manifest_data(bundle_files())
    del data[field]

    with pytest.raises(BundleError):
        write_manifest(tmp_path / "manifest.json", data)

    assert not (tmp_path / "manifest.json").exists()


@pytest.mark.parametrize("override", [{"format": 2}, {"feature_schema": 999}])
def test_unsupported_manifest_is_not_written(tmp_path, override):
    with pytest.raises(BundleError, match="not supported"):
        write_manifest(tmp_path / "manifest.json", manifest_data(bundle_files(), **override))


def test_changed_file_no_longer_matches_the_manifest(tmp_path):
    directory = tmp_path / "bundle"
    write_bundle(directory)
    files = read_manifest(directory / "manifest.json").files
    verify_files(directory, files)

    (directory / "dnf.txt").write_text("changed")

    with pytest.raises(BundleError, match="checksum"):
        verify_files(directory, files)
