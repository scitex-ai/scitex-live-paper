"""The bundle's ``source-version.json``: which version of the sources the paper shows.

An evidence provider in a git project (its Live Paper bundle, a
``source-version`` record) writes the commit the sources were at,
a ready sentence per language, and web links to that commit and to the history
before it. The reader shows the sentence with a history link in its header.
Absent file -> nothing shown; the rest of the bundle never depends on it.

Only what the reader shows is passed on: the sentence (``summary`` ``ja`` /
``en``), the short commit and its date, whether the sources had uncommitted
changes, and the two links -- ``http(s)`` addresses only.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .._django._evidence_files import ResourceError, ResourceReader

__all__ = ["SOURCE_VERSION_FILE", "read_source_version"]

SOURCE_VERSION_FILE = "source-version.json"
_MAX_BYTES = 64 * 1024


def _link(value: Any) -> str | None:
    if isinstance(value, str) and value.startswith(("https://", "http://")) and len(value) < 2048:
        return value
    return None


def _text(value: Any, limit: int = 400) -> str | None:
    return value[:limit] if isinstance(value, str) and value.strip() else None


def read_source_version(root: str | Path) -> dict[str, Any] | None:
    """The shown part of the bundle's ``source-version.json``, or None (absent / unusable)."""
    try:
        with ResourceReader(Path(root)) as reader:
            raw = reader.read(SOURCE_VERSION_FILE, limit=_MAX_BYTES)
        data = json.loads(raw)
    except (ResourceError, UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    shown = {
        "summary": {lang: text for lang in ("ja", "en") if (text := _text(summary.get(lang)))},
        "short": _text(data.get("short"), 40),
        "commit": _text(data.get("commit"), 64),
        "committed_at": _text(data.get("committed_at"), 40),
        "dirty": bool(data.get("dirty") or data.get("uncommitted_sources")),
        "commit_url": _link(data.get("commit_url")),
        "history_url": _link(data.get("history_url")),
    }
    if not shown["summary"] and not shown["short"]:
        return None
    return shown
