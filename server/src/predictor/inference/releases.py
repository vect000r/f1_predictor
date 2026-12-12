import hashlib
import json
import os
import shutil
import tarfile
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from predictor.inference.store import (
    TAG_PATTERN,
    load_bundle,
    load_current,
    read_pointer_tag,
    write_pointer,
)
from predictor.model.bundle import (
    MANIFEST_NAME,
    BundleError,
    is_compatible,
    read_manifest,
    validate_manifest,
)
from predictor.settings import Settings

GITHUB_API_URL = "https://api.github.com"
RELEASES_PER_PAGE = 20
BUNDLE_ASSET = "bundle.tar.gz"
MANIFEST_MAX_BYTES = 1_000_000
UNPACKED_SIZE_FACTOR = 10


@dataclass(frozen=True)
class Release:
    tag: str
    bundle_url: str
    manifest: Mapping[str, Any]


def create_client(settings: Settings) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": settings.user_agent},
        timeout=settings.http_timeout_seconds,
        follow_redirects=True,
    )


def stream_capped(client: httpx.Client, url: str, max_bytes: int) -> Iterator[bytes]:
    if not url.startswith("https://"):
        raise BundleError("asset URL is not HTTPS")
    received = 0
    with client.stream("GET", url) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes():
            received += len(chunk)
            if received > max_bytes:
                raise BundleError("asset is larger than allowed")
            yield chunk


def published_model_releases(client: httpx.Client, repo: str) -> list[Mapping[str, Any]]:
    response = client.get(
        f"{GITHUB_API_URL}/repos/{repo}/releases", params={"per_page": RELEASES_PER_PAGE}
    )
    response.raise_for_status()
    releases = [
        release
        for release in response.json()
        if TAG_PATTERN.fullmatch(release["tag_name"])
        and not release["draft"]
        and not release["prerelease"]
    ]
    return sorted(releases, key=lambda release: release["published_at"], reverse=True)


def fetch_manifest(client: httpx.Client, url: str) -> object:
    body = b"".join(stream_capped(client, url, MANIFEST_MAX_BYTES))
    try:
        return json.loads(body)
    except ValueError:
        return None


def find_release(client: httpx.Client, repo: str) -> Release | None:
    for release in published_model_releases(client, repo):
        assets = {asset["name"]: asset["browser_download_url"] for asset in release["assets"]}
        if MANIFEST_NAME not in assets or BUNDLE_ASSET not in assets:
            continue
        manifest = fetch_manifest(client, assets[MANIFEST_NAME])
        if is_compatible(manifest):
            return Release(release["tag_name"], assets[BUNDLE_ASSET], manifest)
    return None


def is_installed(model_dir: Path, tag: str) -> bool:
    if read_pointer_tag(model_dir) != tag:
        return False
    try:
        load_current(model_dir)
    except Exception:
        return False
    return True


def download_bundle(client: httpx.Client, release: Release, target: Path, max_bytes: int) -> None:
    digest = hashlib.sha256()
    with target.open("wb") as archive:
        for chunk in stream_capped(client, release.bundle_url, max_bytes):
            digest.update(chunk)
            archive.write(chunk)
    if digest.hexdigest() != release.manifest.get("bundle_sha256"):
        raise BundleError("bundle checksum does not match")


def extract_bundle(archive: Path, target: Path, names: set[str], max_bytes: int) -> None:
    with tarfile.open(archive, "r:gz") as bundle:
        members: dict[str, tarfile.TarInfo] = {}
        unpacked = 0
        for member in bundle:
            if not member.isreg() or member.name not in names or member.name in members:
                raise BundleError("bundle holds an unexpected entry")
            unpacked += member.size
            if unpacked > max_bytes:
                raise BundleError("bundle is too large when unpacked")
            members[member.name] = member
        if members.keys() != names:
            raise BundleError("bundle is missing files")
        bundle.extractall(target, members=members.values(), filter="data")


def verify_files(directory: Path, expected: Mapping[str, str]) -> None:
    if read_manifest(directory / MANIFEST_NAME).files != expected:
        raise BundleError("bundle manifest does not match the release manifest")
    for name, checksum in expected.items():
        with (directory / name).open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != checksum:
                raise BundleError("bundle file checksum does not match")


def prune_bundles(model_dir: Path, keep: set[str | None]) -> None:
    for child in model_dir.iterdir():
        if child.is_dir() and TAG_PATTERN.fullmatch(child.name) and child.name not in keep:
            shutil.rmtree(child)


def install_release(client: httpx.Client, release: Release, settings: Settings) -> None:
    files = validate_manifest(release.manifest).files
    model_dir = settings.model_dir
    workspace = model_dir / f".tmp-{release.tag}"
    shutil.rmtree(workspace, ignore_errors=True)
    workspace.mkdir(parents=True)
    try:
        archive = workspace / BUNDLE_ASSET
        content = workspace / "content"
        content.mkdir()
        download_bundle(client, release, archive, settings.model_max_bytes)
        unpacked_limit = settings.model_max_bytes * UNPACKED_SIZE_FACTOR
        extract_bundle(archive, content, {*files, MANIFEST_NAME}, unpacked_limit)
        verify_files(content, files)
        load_bundle(content, release.tag)
        previous = read_pointer_tag(model_dir)
        target = model_dir / release.tag
        shutil.rmtree(target, ignore_errors=True)
        os.replace(content, target)
        write_pointer(model_dir, release.tag)
        prune_bundles(model_dir, {release.tag, previous})
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


def refresh_model(settings: Settings) -> bool:
    with create_client(settings) as client:
        release = find_release(client, settings.model_release_repo)
        if release is None or is_installed(settings.model_dir, release.tag):
            return False
        install_release(client, release, settings)
        return True
