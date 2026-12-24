"""The paper's version, as its repository states it (contract ``paper-version/2``).

A host that keeps the paper in a version-controlled project (the hub keeps a
git repository per project) describes where the paper stands, like ``git
describe --tags``: the latest tag reachable from the current state, how many
changes were made since, and the tags with their dates. Live Paper only shows
it; it never reads a repository itself and never interprets a tag name (any
name is shown as written; ``v1.2.0`` means what its author means by it).

The record, as a host hands it over (``BundleContext.paper_version``) or as a
bundle's ``state.yaml`` carries it under ``paper_version:``::

    {"schema": "paper-version/2",     # "paper-version/1" is read too
     "tag": "v1.2.0" | null,          # latest tag reachable, or null for none
     "changes": 3,                    # changes since that tag (all of them if no tag)
     "tags": [{"name": "v1.2.0", "date": "2026-12-01T10:00:00+00:00"}, ...],  # newest first
     # optional, new in /2:
     "commit": "a1b2c3d4...",         # the commit shown (hex, 4-64 characters)
     "date": "2026-12-14T09:00:00+00:00",  # that commit's date (ISO 8601)
     "dirty": false,                  # the working tree had uncommitted edits
     "latest": {"label": "v1.3.0", "url": "https://..." | null},  # a newer version exists
     "name": "Spring issue, 2nd edition"}  # how people should read the tag

``name`` is only another way to say ``tag``: it is shown in its place while the
paper is exactly on that tag, and never with changes or uncommitted edits. The
tag stays the identity (file names, comparisons) and stands in the tooltip. A
name is one line of at most :data:`MAX_NAME` characters; one that is not is
ignored, and the tag is shown.

The one line every surface shows (:meth:`PaperVersion.label`) is
``<tag or short commit> · <YYYY-MM-DD>``: ``v1.2.0 · 2026-12-01`` on a tag,
``draft a1b2c3d · 2026-12-14`` on an untagged commit, with ``(uncommitted
edits)`` for a dirty tree. A record without a commit (``/1``) keeps the
words it can say without one. Without any record no line is shown,
and the page's ``<meta>`` says :data:`UNKNOWN_LABEL`; nothing is invented.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

SCHEMA = "paper-version/2"
#: Every schema the reader accepts; ``/1`` records have no commit or date.
SCHEMAS = frozenset({"paper-version/1", SCHEMA})
#: The most tags kept for the list under the label.
MAX_TAGS = 50
#: The most characters of a ``name``.
MAX_NAME = 80
#: What a program reads when nothing records the paper's version. A reader is
#: shown no version line then (:func:`version_context`).
UNKNOWN_LABEL = "version unknown"
#: Notes beside a version that the paper itself states.
STATED = "Stated by the author."
STATED_UNKNOWN = "Stated by the author; not found in the project's tags."
PROJECT_MOVED = "The project has changed since this version."
#: Characters of a commit shown in the label.
SHORT_COMMIT = 7
_HEX = re.compile(r"[0-9a-fA-F]{4,64}")


@dataclass(frozen=True)
class TagRef:
    """One tag: its name as written, and its date (ISO 8601, may be empty)."""

    name: str
    date: str = ""


@dataclass(frozen=True)
class LatestRef:
    """The newest version, when the one shown is older: its label and its page."""

    label: str
    url: str | None = None


@dataclass(frozen=True)
class PaperVersion:
    """Where the paper stands against its repository's tags."""

    tag: str | None = None
    changes: int = 0
    tags: tuple[TagRef, ...] = field(default_factory=tuple)
    commit: str | None = None
    date: str = ""
    dirty: bool = False
    latest: LatestRef | None = None
    #: Who says so, when the paper itself states its version beside a host's record.
    note: str = ""
    #: How people should read ``tag``; shown only while :attr:`on_tag`.
    name: str = ""

    @property
    def short_commit(self) -> str | None:
        return self.commit[:SHORT_COMMIT].lower() if self.commit else None

    @property
    def on_tag(self) -> bool:
        """Exactly a tagged state: on the tag, nothing changed, nothing edited."""
        return bool(self.tag) and self.changes <= 0 and not self.dirty

    def moment(self) -> str:
        """The date of the state shown, as recorded: its commit's, else its tag's."""
        if self.date:
            return self.date
        if self.on_tag:
            for ref in self.tags:
                if ref.name == self.tag and ref.date:
                    return ref.date
        return ""

    def moment_with_time(self) -> str:
        """:meth:`moment` where it names a time too; "" for a day alone, which no zone moves."""
        at = self.moment()
        return at if len(at) > len("2026-12-24") else ""

    def day(self) -> str:
        """``YYYY-MM-DD`` of :meth:`moment`, in the zone it was recorded in."""
        return self.moment()[:10]

    def _head(self) -> str:
        if self.on_tag:
            return self.name or str(self.tag)
        edits = " (uncommitted edits)" if self.dirty else ""
        if self.short_commit:
            return f"draft {self.short_commit}{edits}"
        # A /1 record names no commit: say what it does say.
        if self.dirty:
            return f"draft {self.tag or '(no version tag)'}{edits}"
        if not self.tag:
            return "Work in progress (no version tag)"
        noun = "change" if self.changes == 1 else "changes"
        return f"{self.tag} + {self.changes} {noun} (work in progress)"

    def label(self) -> str:
        """The one line every place that shows the paper's version uses."""
        day = self.day()
        return f"{self._head()} · {day}" if day else self._head()

    @property
    def named_tag(self) -> str:
        """The tag behind a name that is shown in its place; empty when the label says the tag itself."""
        return str(self.tag) if self.on_tag and self.name else ""

    def exact(self) -> str:
        """The label with the tag itself, for whatever a program reads or a reader copies."""
        return replace(self, name="").label()

    def detail(self) -> str:
        """What the label leaves out: the tag behind a name, how a draft relates to the last tag."""
        if self.on_tag:
            return "; ".join(part for part in (self.named_tag, self.note) if part)
        if not self.tag:
            return "no version tag yet"
        parts = []
        if self.changes > 0:
            noun = "change" if self.changes == 1 else "changes"
            parts.append(f"{self.changes} {noun} after {self.tag}")
        if self.dirty:
            parts.append(f"uncommitted edits on {self.tag}")
        return "; ".join([*parts, *([self.note] if self.note else [])])

    @property
    def is_older(self) -> bool:
        """The host says a newer version than this one exists."""
        return self.latest is not None and self.latest.label not in {
            replace(self, name="")._head(),
            self.tag,
        }

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "schema": SCHEMA,
            "label": self.label(),
            "tag": self.tag,
            "name": self.name or None,
            "changes": self.changes,
            "tags": [{"name": t.name, "date": t.date} for t in self.tags],
            "commit": self.commit,
            "date": self.date,
            "dirty": self.dirty,
            "latest": (
                {"label": self.latest.label, "url": self.latest.url}
                if self.latest is not None
                else None
            ),
        }
        return out

    @classmethod
    def from_mapping(cls, record: Mapping[str, Any]) -> PaperVersion:
        """Validate a ``paper-version/1`` or ``/2`` record; ValueError when malformed."""
        if not isinstance(record, Mapping) or record.get("schema") not in SCHEMAS:
            raise ValueError(f"paper version: expected schema one of {sorted(SCHEMAS)}")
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
            tags.append(TagRef(item["name"], _text(item.get("date"), "a tag's 'date'")))
        commit = record.get("commit")
        if commit is not None and (
            not isinstance(commit, str) or not _HEX.fullmatch(commit)
        ):
            raise ValueError("paper version: 'commit' must be 4-64 hex characters")
        dirty = record.get("dirty", False)
        if not isinstance(dirty, bool):
            raise ValueError("paper version: 'dirty' must be true or false")
        return cls(
            tag=tag,
            changes=changes,
            tags=tuple(tags),
            commit=commit,
            date=_text(record.get("date"), "'date'"),
            dirty=dirty,
            latest=_latest(record.get("latest")),
            name=_name(record.get("name")),
        )

    @classmethod
    def from_state(
        cls, version: str | None, built_at: str | None
    ) -> PaperVersion | None:
        """A bundle's own ``state.yaml`` ``version`` (and ``built_at`` date), if stated."""
        if not version or not version.strip():
            return None
        return cls(tag=version.strip(), date=built_at or "")


def _text(value: Any, what: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"paper version: {what} must be a string")
    return value


def _name(value: Any) -> str:
    """A record's ``name`` on one line, or empty when it is not one: it must never break a page."""
    if not isinstance(value, str):
        return ""
    name = value.strip()
    # Control and format characters (line breaks, text direction), line and paragraph separators.
    if len(name) > MAX_NAME or any(
        unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in name
    ):
        return ""
    return name


def _latest(value: Any) -> LatestRef | None:
    if value is None:
        return None
    if not isinstance(value, Mapping) or not isinstance(value.get("label"), str):
        raise ValueError("paper version: 'latest' needs a 'label'")
    url = value.get("url")
    if url is not None and (
        not isinstance(url, str)
        or not url.startswith(("https://", "http://", "/"))
        or url.startswith("//")
    ):
        raise ValueError("paper version: 'latest.url' must be an http(s) or site path")
    return LatestRef(value["label"], url or None)


def coerce(value: Any) -> PaperVersion | None:
    """A :class:`PaperVersion` from itself, a record, or ``None``."""
    if value is None or isinstance(value, PaperVersion):
        return value
    return PaperVersion.from_mapping(value)


def _stated_beside(stated: PaperVersion, host: PaperVersion | None) -> PaperVersion:
    """The version a bundle states in full, beside what its host knows of the project.

    The version stands beside this bundle's PDF, so the bundle names it; the host
    describes the project as it is now. What only the host can know stays, that a
    newer version exists, but only when its tags include the stated one: else they
    are about something else, for example another paper of the same project.

    Tags are compared by name. A host with several papers in one project has to
    pass the tags of this paper alone, or tags that name the paper
    (``city-report-v2``): a paper's "v2" and a project's "v2" look the same here.
    """
    if host is None:
        return stated
    order = [ref.name for ref in host.tags]
    known = {*order, *([host.tag] if host.tag else [])}
    if stated.tag not in known:
        return replace(stated, note=STATED_UNKNOWN if known else STATED)
    latest = host.latest or stated.latest
    # Tags come newest first: the host's own tag before the stated one is a newer version.
    if latest is None and stated.tag in order and host.tag in order[: order.index(stated.tag)]:
        latest = LatestRef(str(host.tag))
    moved = host.tag != stated.tag or host.changes > 0 or host.dirty
    return replace(
        stated, tags=stated.tags or host.tags, latest=latest, note=PROJECT_MOVED if moved else ""
    )


def recorded_paper_version(
    host: Any = None, paper_state: Any = None, root: Any = None
) -> PaperVersion | None:
    """:func:`resolve_paper_version`, but only when the host or the bundle states a full record.

    For the surfaces that say nothing rather than fall back to the short ``version``
    or a commit.
    """
    if host is None and getattr(paper_state, "paper_version", None) is None:
        return None
    return resolve_paper_version(host, paper_state, root)


def resolve_paper_version(
    host: Any = None, paper_state: Any = None, root: Any = None
) -> PaperVersion | None:
    """The version a surface shows, from the most specific source that has one.

    1. the bundle's ``state.yaml`` ``paper_version:`` record, a full statement of
       its own version, with what the host knows beside it (:func:`_stated_beside`);
    2. the host's record (``BundleContext.paper_version``, from its repository);
    3. the bundle's ``state.yaml`` ``version`` (+ ``built_at`` date);
    4. the commit in the ``source-version.json`` of the bundle at *root*.

    ``None`` when none of them states it; the surface then shows no version, and
    its ``<meta>`` says :data:`UNKNOWN_LABEL` rather than guess.
    """
    found = coerce(host)
    recorded = coerce(getattr(paper_state, "paper_version", None))
    if recorded is not None:
        return _stated_beside(recorded, found)
    if found is not None:
        return found
    stated = PaperVersion.from_state(
        getattr(paper_state, "version", None), getattr(paper_state, "built_at", None)
    )
    return stated or (_from_sources(root) if root is not None else None)


def _from_sources(root: Any) -> PaperVersion | None:
    """The commit the bundle's sources were at, if its file names one."""
    from .evidence.source_version import read_source_version

    source = read_source_version(root) or {}
    commit = source.get("commit") or source.get("short")
    if not commit or not _HEX.fullmatch(commit):
        return None
    return PaperVersion(
        commit=commit, date=source.get("committed_at") or "", dirty=source["dirty"]
    )


def version_label(version: PaperVersion | None) -> str:
    """:meth:`PaperVersion.label`, or :data:`UNKNOWN_LABEL` without a version."""
    return version.label() if version is not None else UNKNOWN_LABEL


def version_context(version: PaperVersion | None) -> dict[str, Any]:
    """Template variables every rendered surface shares for the version."""
    return {
        "paper_version_label": version_label(version),
        "paper_version_exact": version.exact() if version is not None else UNKNOWN_LABEL,
        # The moment behind the label's day: the page shows it in the reader's zone.
        "paper_version_at": version.moment_with_time() if version is not None else "",
        "paper_version_tag": version.named_tag if version is not None else "",
        "paper_version_detail": version.detail()
        if version is not None
        else ("nothing recorded which version of the paper this is"),
        "paper_version_known": version is not None,
        # After a page's title. A paper without a version says nothing there: a
        # reader would take "version unknown" for a fault. Programs still find
        # it in <meta name="scitex-paper-version">.
        "paper_version_suffix": (
            f" · {version_label(version)}" if version is not None else ""
        ),
        "paper_version_latest": (
            version.latest if version is not None and version.is_older else None
        ),
    }
