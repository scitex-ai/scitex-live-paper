"""Files the author keeps out of the published project, each with the reason.

``<project>/.scitex/live-paper/config.yaml``::

    not_published:
      - path: data/raw/session_log.jsonl   # a file, or a folder with all in it
        reason: It names other users of the machine.

The entry matters only where the file is absent: the number then reads "as of
the record of <day>" with this reason, never green. A file that is there is
compared as any other, listed or not. The paths and reasons are shown to every
reader of the paper.

Files the record found outside the project have no path here to list. One
reason speaks for all of them::

    outside_not_published: The raw outputs name accounts and machines.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path, PurePosixPath
from typing import Any

import scitex_logging

from ._project_config import CONFIG, read_config, read_list

__all__ = ["MAX_REASON", "read_not_published", "read_outside_reason", "reason_for"]

MAX_REASON = 200
_log = scitex_logging.getLogger(__name__)


def _reason(text: Any) -> str | None:
    """*text* on one line; None when it is no reason that can be shown."""
    reason = " ".join(text.split()) if isinstance(text, str) else ""
    return reason if 0 < len(reason) <= MAX_REASON else None


def _entry(item: Any) -> tuple[str, str] | None:
    """``(path, reason)`` of one entry; None for one that says too little or leads out."""
    if not isinstance(item, Mapping):
        return None
    path, reason = item.get("path"), _reason(item.get("reason"))
    if not isinstance(path, str) or reason is None:
        return None
    parts = PurePosixPath(path.strip()).parts
    if not parts or parts[0] == "/" or ".." in parts:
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


def read_outside_reason(roots: Iterable[Path]) -> str | None:
    """The author's reason for all files outside the project; the last root has the last word."""
    found = None
    for root in roots:
        text = read_config(root).get("outside_not_published")
        if text is None:
            continue
        reason = _reason(text)
        if reason is None:
            _log.warning("%s: outside_not_published needs a reason of at most %d characters", CONFIG, MAX_REASON)
        else:
            found = reason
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
