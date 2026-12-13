"""The paper's version, as its repository's tags state it (contract ``paper-version/1``).

A host that keeps the paper in a version-controlled project (the hub keeps a
git repository per project) describes where the paper stands, like ``git
describe --tags``: the latest tag reachable from the current state, how many
changes were made since, and the tags with their dates. Live Paper only shows
it; it never reads a repository itself and never interprets a tag name (any
name is shown as written; ``v1.2.0`` means what its author means by it).

The record, as a host hands it over (``BundleContext.paper_version``)::

    {"schema": "paper-version/1",
     "tag": "v1.2.0" | null,          # latest tag reachable, or null for none
     "changes": 3,                    # changes since that tag (all of them if no tag)
     "tags": [{"name": "v1.2.0", "date": "2026-12-01T10:00:00+00:00"}, ...]}  # newest first
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

SCHEMA = "paper-version/1"
#: The most tags kept for the list under the label.
MAX_TAGS = 50


@dataclass(frozen=True)
class TagRef:
    """One tag: its name as written, and its date (ISO 8601, may be empty)."""

    name: str
    date: str = ""


@dataclass(frozen=True)
class PaperVersion:
    """Where the paper stands against its repository's tags."""

    tag: str | None = None
    changes: int = 0
    tags: tuple[TagRef, ...] = field(default_factory=tuple)

    def label(self) -> str:
        """The one line every place that shows the paper's version uses.

        ``v1.2.0`` on a tag; ``v1.2.0 + 3 changes (work in progress)`` after
        it; ``Work in progress (no version tag)`` when nothing is tagged.
        """
        if not self.tag:
            return "Work in progress (no version tag)"
        if self.changes <= 0:
            return self.tag
        noun = "change" if self.changes == 1 else "changes"
        return f"{self.tag} + {self.changes} {noun} (work in progress)"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "label": self.label(),
            "tag": self.tag,
            "changes": self.changes,
            "tags": [{"name": t.name, "date": t.date} for t in self.tags],
        }

    @classmethod
    def from_mapping(cls, record: Mapping[str, Any]) -> PaperVersion:
        """Validate a host's ``paper-version/1`` record; ValueError when malformed."""
        if not isinstance(record, Mapping) or record.get("schema") != SCHEMA:
            raise ValueError(f"paper version: expected schema {SCHEMA!r}")
        tag = record.get("tag")
        if tag is not None and (not isinstance(tag, str) or not tag.strip()):
            raise ValueError("paper version: 'tag' must be a non-empty string or null")
        changes = record.get("changes", 0)
        if isinstance(changes, bool) or not isinstance(changes, int) or changes < 0:
            raise ValueError("paper version: 'changes' must be a non-negative integer")
        tags = []
        for item in list(record.get("tags") or [])[:MAX_TAGS]:
            if not isinstance(item, Mapping) or not isinstance(item.get("name"), str):
                raise ValueError("paper version: each tag needs a 'name'")
            date = item.get("date") or ""
            if not isinstance(date, str):
                raise ValueError("paper version: a tag's 'date' must be a string")
            tags.append(TagRef(item["name"], date))
        return cls(tag=tag, changes=changes, tags=tuple(tags))
