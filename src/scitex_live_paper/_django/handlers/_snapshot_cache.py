"""A small disk cache for snapshot downloads (the one-file reader).

Rendering the one-file reader packs PDF.js, the PDFs and every claim into one
file; for the same paper version and the same evidence it is the same file.
:func:`cached_bytes` keeps the last few, keyed by a digest of what they are
made of (the package version, the bundle's files by size and mtime, the
paper's recorded version and the evidence), in the system temp directory.
A failure to read or write the cache only costs a fresh render.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

__all__ = ["MEASURE", "bundle_signature", "cached_bytes", "wants_measure"]

#: How many cached files to keep.
KEEP = 16

#: The query flag that asks a download endpoint for its size instead of the file.
MEASURE = "measure"


def wants_measure(request) -> bool:
    """Whether *request* asks for the download's size (``?measure=1``).

    The flag is taken off the request's query before anything reads it: what
    is built from the query (the one-file reader's links) is then the very
    file the download serves, so the size is that file's, byte for byte.
    """
    if request.GET.get(MEASURE, "").strip().lower() not in {"1", "true", "yes", "on"}:
        return False
    query = request.GET.copy()
    query.pop(MEASURE, None)
    request.GET = query
    return True


def _cache_dir() -> Path:
    return Path(tempfile.gettempdir()) / "scitex-live-paper-snapshots"


def bundle_signature(root: Path) -> list:
    """*root* and (relative path, size, mtime) of every file under it, sorted."""
    root = Path(root)
    rows = [[str(root), 0, 0]]
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in filenames:
            path = Path(dirpath) / name
            try:
                stat = path.stat()
            except OSError:
                continue
            rows.append(
                [path.relative_to(root).as_posix(), stat.st_size, stat.st_mtime_ns]
            )
    return sorted(rows)


def cached_bytes(parts: object, suffix: str, build: Callable[[], bytes]) -> bytes:
    """The bytes for *parts* (JSON-able), built by *build* on a miss."""
    key = hashlib.sha256(
        json.dumps(parts, sort_keys=True, default=str).encode()
    ).hexdigest()
    directory = _cache_dir()
    path = directory / f"{key}{suffix}"
    try:
        body = path.read_bytes()
        os.utime(path)  # most recently used
        return body
    except OSError:
        pass
    body = build()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=directory, suffix=".part")
        with os.fdopen(handle, "wb") as stream:
            stream.write(body)
        os.replace(temporary, path)
        cached = sorted(
            directory.glob(f"*{suffix}"), key=lambda p: p.stat().st_mtime, reverse=True
        )
        for stale in cached[KEEP:]:
            stale.unlink(missing_ok=True)
    except OSError:
        pass
    return body
