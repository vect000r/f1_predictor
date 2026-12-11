import csv
import hashlib
import io
import logging
import os
import re
import tempfile
import zipfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from predictor.sources.http import QUIET_LOGGER_NAMES

DUMP_KIND = "delayed_dumps"
DUMP_FORMAT = "csv"
TABLE_PREFIX = "formula_one_"
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
CHUNK_BYTES = 1 << 20


class DumpError(Exception):
    pass


@dataclass(frozen=True)
class DumpInfo:
    sha256: str
    uploaded_at: datetime
    download_url: str


def create_dump_client(
    user_agent: str, timeout: float, transport: httpx.BaseTransport | None = None
) -> httpx.Client:
    for name in QUIET_LOGGER_NAMES:
        logging.getLogger(name).setLevel(logging.WARNING)
    return httpx.Client(
        headers={"User-Agent": user_agent},
        timeout=timeout,
        follow_redirects=True,
        transport=transport,
    )


def fetch_dump_info(client: httpx.Client, url: str) -> DumpInfo:
    response = client.get(url)
    response.raise_for_status()
    try:
        entry = response.json()[DUMP_KIND][DUMP_FORMAT]
        sha256 = entry["file_hash"].lower()
        uploaded_at = datetime.fromisoformat(entry["uploaded_at"])
        download_url = str(entry["download_url"])
    except (AttributeError, KeyError, TypeError, ValueError):
        raise DumpError("dump metadata has an unexpected shape") from None
    if not SHA256_PATTERN.fullmatch(sha256):
        raise DumpError("dump metadata has an invalid sha256")
    if uploaded_at.tzinfo is None:
        uploaded_at = uploaded_at.replace(tzinfo=UTC)
    return DumpInfo(sha256, uploaded_at, download_url)


def file_sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def obtain_dump(client: httpx.Client, info: DumpInfo, directory: Path, max_bytes: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"jolpica-{info.sha256[:16]}.zip"
    if target.is_file() and file_sha256(target) == info.sha256:
        return target
    handle, name = tempfile.mkstemp(dir=directory, suffix=".part")
    partial = Path(name)
    try:
        with os.fdopen(handle, "wb") as output:
            sha256 = stream_to(client, info.download_url, output, max_bytes)
        if sha256 != info.sha256:
            raise DumpError("dump sha256 does not match its metadata")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def stream_to(client: httpx.Client, url: str, output: io.BufferedWriter, max_bytes: int) -> str:
    digest = hashlib.sha256()
    size = 0
    with client.stream("GET", url) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(CHUNK_BYTES):
            size += len(chunk)
            if size > max_bytes:
                raise DumpError(f"dump is larger than {max_bytes} bytes")
            digest.update(chunk)
            output.write(chunk)
    return digest.hexdigest()


def read_table(
    archive: zipfile.ZipFile, table: str, columns: Sequence[str]
) -> Iterator[dict[str, str]]:
    name = f"{TABLE_PREFIX}{table}.csv"
    try:
        member = archive.open(name)
    except KeyError:
        raise DumpError(f"dump is missing {name}") from None
    with member, io.TextIOWrapper(member, encoding="utf-8", newline="") as text:
        reader = csv.DictReader(text)
        missing = set(columns) - set(reader.fieldnames or ())
        if missing:
            raise DumpError(f"{name} is missing columns: {', '.join(sorted(missing))}")
        yield from reader
