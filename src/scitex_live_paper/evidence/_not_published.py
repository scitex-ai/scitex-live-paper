"""Files the author keeps out of the published project, each with the reason.

``<project>/.scitex/live-paper/config.yaml``::

    not_published:
      - path: data/raw/session_log.jsonl   # a file, or a folder with all in it
        reason: It names other users of the machine.

The entry matters only where the file is absent: the number then reads "as of
the record of <day>" with this reason, never green. A file that is there is
compared as any other, listed or not. The paths and reasons are shown to every
reader of the paper.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path, PurePosixPath
from typing import Any

import scitex_logging

from ._project_config import CONFIG, read_list

__all__ = ["MAX_REASON", "read_not_published", "reason_for"]

MAX_REASON = 200
_log = scitex_logging.getLogger(__name__)


def _entry(item: Any) -> tuple[str, str] | None:
    """``(path, reason)`` of one entry; None for one that says too little or leads out."""
    if not isinstance(item, Mapping):
        return None
    path, reason = item.get("path"), item.get("reason")
    if not isinstance(path, str) or not isinstance(reason, str):
        return None
    reason = " ".join(reason.split())
    parts = PurePosixPath(path.strip()).parts
    if not parts or parts[0] == "/" or ".." in parts:
        return None
    if not reason or len(reason) > MAX_REASON:
        return None
    return "/".join(parts), reason


def _read(root: Path) -> dict[str, str]:
    found = {}
    for number, item in enumerate(read_list(root, "not_published"), 1):
        entry = _entry(item)
        if entry is None:
            _log.warning(
                "%s: not_published entry %d needs a path inside the project and a reason of at most %d characters",
                CONFIG,
                number,
                MAX_REASON,
            )
        else:
            found[entry[0]] = entry[1]
    return found


def read_not_published(roots: Iterable[Path]) -> dict[str, str]:
    """``{path: reason}`` from the settings beneath *roots*; the last root has the last word."""
    found: dict[str, str] = {}
    for root in roots:
        found.update(_read(root))
    return found


def reason_for(path: str, listed: Mapping[str, str]) -> str | None:
    """The author's reason for *path*: its own entry, else that of the nearest folder above it."""
    name = PurePosixPath(path)
    if not listed or ".." in name.parts:
        return None
    for place in (name, *name.parents):
        if str(place) in listed:
            return listed[str(place)]
    return None
