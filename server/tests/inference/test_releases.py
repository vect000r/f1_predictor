import tarfile

import httpx
import pytest
import respx

from model_bundles import build_bundle, bundle_files, file_entry, sha256
from predictor.inference.releases import refresh_model
from predictor.inference.store import ModelStore, read_pointer_tag
from predictor.model.bundle import BundleError
from predictor.settings import Settings

REPO = "owner/repo"
LIST_URL = f"https://api.github.com/repos/{REPO}/releases"
OLD = "model-2030-01-01-1"
MIDDLE = "model-2030-02-01-2"
NEW = "model-2030-03-01-3"


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, model_dir=tmp_path / "models", model_release_repo=REPO)


@pytest.fixture
def github():
    with respx.mock(assert_all_called=False) as router:
        yield router


def asset_url(tag, name):
    return f"https://downloads.example/{tag}/{name}"


def release(github, tag, bundle=None, **flags):
    archive, manifest = bundle or build_bundle()
    github.get(asset_url(tag, "manifest.json")).respond(json=manifest)
    github.get(asset_url(tag, "bundle.tar.gz"), name=tag).respond(content=archive)
    return {
        "tag_name": tag,
        "draft": False,
        "prerelease": False,
        "published_at": f"{tag[6:16]}T00:00:00Z",
        "assets": [
            {"name": name, "browser_download_url": asset_url(tag, name)}
            for name in ("manifest.json", "bundle.tar.gz")
        ],
        **flags,
    }


def publish(github, *releases):
    github.get(LIST_URL).respond(json=list(releases))


def installed_dirs(settings):
    return sorted(child.name for child in settings.model_dir.iterdir() if child.is_dir())


def test_installs_the_newest_release_and_sends_no_token(github, settings):
    publish(github, release(github, OLD), release(github, NEW))

    assert refresh_model(settings) is True

    assert ModelStore(settings.model_dir).current().tag == NEW
    assert installed_dirs(settings) == [NEW]
    request = github.calls[0].request
    assert request.url.params["per_page"] == "20"
    assert request.headers["User-Agent"] == settings.user_agent
    assert "Authorization" not in request.headers


@pytest.mark.parametrize(
    "newer",
    [
        {"bundle": build_bundle(feature_schema=999)},
        {"bundle": build_bundle(format=2)},
        {"draft": True},
        {"prerelease": True},
        {"assets": []},
    ],
)
def test_skips_releases_that_cannot_be_used(github, settings, newer):
    publish(github, release(github, NEW, **newer), release(github, OLD))

    assert refresh_model(settings) is True

    assert read_pointer_tag(settings.model_dir) == OLD
    assert not github[NEW].called


def test_ignores_releases_without_the_model_tag(github, settings):
    publish(github, {"tag_name": "v1.0.0", "draft": False, "prerelease": False})

    assert refresh_model(settings) is False
    assert not settings.model_dir.exists()


def test_does_not_download_the_current_release_again(github, settings):
    publish(github, release(github, NEW))
    refresh_model(settings)

    assert refresh_model(settings) is False
    assert github[NEW].call_count == 1


def test_downloads_again_when_the_current_bundle_is_damaged(github, settings):
    publish(github, release(github, NEW))
    refresh_model(settings)
    (settings.model_dir / NEW / "dnf.txt").unlink()
    (settings.model_dir / NEW / "history.sqlite").unlink()

    assert refresh_model(settings) is True
    assert ModelStore(settings.model_dir).current().tag == NEW


def test_keeps_only_the_current_and_previous_bundles(github, settings):
    for tag in (OLD, MIDDLE, NEW):
        publish(github, release(github, tag))
        refresh_model(settings)

    assert installed_dirs(settings) == [MIDDLE, NEW]
    assert read_pointer_tag(settings.model_dir) == NEW


def assert_rejected_and_old_bundle_kept(github, settings, bad, error=BundleError):
    publish(github, release(github, OLD))
    refresh_model(settings)
    publish(github, release(github, NEW, bundle=bad))

    with pytest.raises(error):
        refresh_model(settings)

    assert ModelStore(settings.model_dir).current().tag == OLD
    assert installed_dirs(settings) == [OLD]


def link_entry(name, kind):
    info = tarfile.TarInfo(name)
    info.type = kind
    info.linkname = "/etc/passwd"
    return info, b""


@pytest.mark.parametrize(
    "entry",
    [
        file_entry("../x", b"x"),
        file_entry("/tmp/x", b"x"),
        file_entry("extra.txt", b"x"),
        file_entry("dnf.txt", b"x"),
        link_entry("extra.txt", tarfile.SYMTYPE),
        link_entry("extra.txt", tarfile.LNKTYPE),
    ],
    ids=["parent", "absolute", "extra", "duplicate", "symlink", "hardlink"],
)
def test_rejects_a_malicious_archive(github, settings, entry):
    bad = build_bundle(extra_entries=[entry])

    assert_rejected_and_old_bundle_kept(github, settings, bad)

    assert not (settings.model_dir / "x").exists()


def test_rejects_a_symlink_in_place_of_a_listed_file(github, settings):
    files = bundle_files()
    listed = dict(files)
    del files["dnf.txt"]
    archive, _ = build_bundle(files, extra_entries=[link_entry("dnf.txt", tarfile.SYMTYPE)])
    _, manifest = build_bundle(listed)
    manifest["bundle_sha256"] = sha256(archive)

    assert_rejected_and_old_bundle_kept(github, settings, (archive, manifest))


def test_rejects_a_wrong_bundle_checksum(github, settings):
    archive, manifest = build_bundle()
    bad = archive, {**manifest, "bundle_sha256": "0" * 64}

    assert_rejected_and_old_bundle_kept(github, settings, bad)


def test_rejects_a_wrong_file_checksum(github, settings):
    files = bundle_files()
    checksums = {name: "0" * 64 for name in files}

    assert_rejected_and_old_bundle_kept(github, settings, build_bundle(files, files=checksums))


def test_rejects_a_booster_that_does_not_parse(github, settings):
    bad = build_bundle(bundle_files(**{"quali.txt": b"not a model"}))

    assert_rejected_and_old_bundle_kept(github, settings, bad, error=Exception)


def test_rejects_a_download_over_the_size_cap(github, settings):
    publish(github, release(github, NEW))
    small = settings.model_copy(update={"model_max_bytes": 100})

    with pytest.raises(BundleError, match="larger"):
        refresh_model(small)

    assert read_pointer_tag(settings.model_dir) is None
    assert list(settings.model_dir.iterdir()) == []


def test_rejects_an_asset_url_without_https(github, settings):
    insecure = release(github, NEW)
    insecure["assets"][0]["browser_download_url"] = "http://downloads.example/manifest.json"
    publish(github, insecure)

    with pytest.raises(BundleError, match="HTTPS"):
        refresh_model(settings)


def test_a_failed_listing_raises(github, settings):
    github.get(LIST_URL).respond(403)

    with pytest.raises(httpx.HTTPStatusError):
        refresh_model(settings)
