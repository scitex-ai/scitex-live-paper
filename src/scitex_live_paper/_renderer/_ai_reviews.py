"""Reviews of a paper written by an AI, shown to its readers when the authors name them.

``<project>/.scitex/live-paper/config.yaml``::

    ai_reviews:
      - file: round-1.md            # directly in .scitex/live-paper/reviews/
        title: Round 1
        date: 2026-12-24
        model: Claude Opus 5.6

Off unless named: a file that is only in the folder is not shown, and there is
no switch for the whole folder. Each record needs all four fields.

The text is Markdown from the project, which is input from outside: no raw
HTML, no pictures, and links only to web and mail addresses. It is always shown
under the line that an AI wrote it (:data:`WRITTEN_BY_AI`).
"""

from __future__ import annotations

import datetime
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Any

import scitex_logging
from markdown_it import MarkdownIt

from .._django._evidence_files import ResourceError, ResourceReader
from ..evidence._project_config import CONFIG, read_list

__all__ = [
    "FOLDER",
    "MAX_RECORDS",
    "MAX_RECORD_BYTES",
    "MAX_TOTAL_BYTES",
    "WRITTEN_BY_AI",
    "AiReview",
    "read_ai_reviews",
    "shows_ai_reviews",
    "to_html",
]

FOLDER = ".scitex/live-paper/reviews"
MAX_RECORDS = 50
# Hostile Markdown takes long to render (512 KiB of "![": 9.5 s); these keep a visit short.
MAX_RECORD_BYTES = 128 * 1024
MAX_TOTAL_BYTES = 512 * 1024
_MAX_TEXT = 200

#: Stands on the page and above every record: what the record is, nothing about
#: the paper, which a journal may have reviewed. Never called peer review.
WRITTEN_BY_AI = {
    "en": "Written by an AI on behalf of the authors. This is not a review by an outside person.",
    "ja": "著者の依頼でAIが書いたものです。外部の人による確認ではありません。",
}

_FILE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,120}\.md")
_LINK = re.compile(r"(?:https?://[^/\s]|mailto:[^\s])", re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
_log = scitex_logging.getLogger(__name__)


@dataclass(frozen=True)
class AiReview:
    """One record: what the authors say of it, and its text as safe HTML."""

    title: str
    date: str
    model: str
    html: str


def _line(value: Any) -> str | None:
    """One short line of text, else None."""
    if not isinstance(value, str) or _CONTROL.search(value):
        return None
    text = value.strip()
    return text if 0 < len(text) <= _MAX_TEXT else None


def _day(value: Any) -> str | None:
    """A day as ``YYYY-MM-DD``, as YAML reads it (a date) or as text."""
    if isinstance(value, datetime.datetime):
        value = value.date()
    if isinstance(value, datetime.date):
        return value.isoformat()
    try:
        return datetime.date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return None


def _named(item: Any) -> tuple[str, str, str, str] | None:
    """``(file, title, day, model)`` of one entry; None when a field is missing or unusable."""
    if not isinstance(item, Mapping):
        return None
    file = item.get("file")
    if not isinstance(file, str) or not _FILE.fullmatch(file):
        return None
    found = (_line(item.get("title")), _day(item.get("date")), _line(item.get("model")))
    return (file, *found) if all(found) else None


class _Safe(MarkdownIt):
    def validateLink(self, url: str) -> bool:  # noqa: N802 - the library's name
        return bool(_LINK.match(url)) and super().validateLink(url)


def _markdown() -> MarkdownIt:
    md = _Safe("commonmark", {"html": False}).enable("table")

    def link_open(tokens, at, options, env):
        tokens[at].attrSet("rel", "noopener noreferrer nofollow")
        return md.renderer.renderToken(tokens, at, options, env)

    # A picture would be loaded from elsewhere: its description stands in for it.
    md.renderer.rules["image"] = lambda tokens, at, options, env: escape(tokens[at].content)
    md.renderer.rules["link_open"] = link_open
    # The record's headings stand below the page's (h1) and the record's own (h2).
    md.core.ruler.push("lower_headings", _lower_headings)
    return md


def _lower_headings(state) -> None:
    for token in state.tokens:
        if token.type in ("heading_open", "heading_close"):
            token.tag = f"h{min(int(token.tag[1]) + 2, 6)}"


@lru_cache(maxsize=32)
def to_html(text: str) -> str:
    """Markdown *text* as HTML that carries nothing but text, structure and outside links."""
    return _markdown().render(text)


def shows_ai_reviews(root: Path) -> bool:
    """Whether the page has a record to show: asked on every load of the reader, so nothing is rendered."""
    for item in read_list(root, "ai_reviews")[:MAX_RECORDS]:
        named = _named(item)
        if named is None:
            continue
        try:
            with ResourceReader(root) as reader:
                reader.read(f"{FOLDER}/{named[0]}", limit=MAX_RECORD_BYTES).decode("utf-8")
        except (ResourceError, UnicodeDecodeError):
            continue
        return True
    return False


def read_ai_reviews(root: Path) -> tuple[list[AiReview], list[str]]:
    """``(records, problems)`` of the project at *root*, in the order of its settings.

    *problems* tells the owner, in words, which named records are not shown;
    a visitor is not told.
    """
    records, problems, left = [], [], MAX_TOTAL_BYTES
    listed = read_list(root, "ai_reviews")
    if not listed:
        return records, problems
    if len(listed) > MAX_RECORDS:
        problems.append(f"Only the first {MAX_RECORDS} of the {len(listed)} named records are shown.")
    try:
        with ResourceReader(root) as reader:
            for number, item in enumerate(listed[:MAX_RECORDS], 1):
                named = _named(item)
                if named is None:
                    problems.append(
                        f"Record {number} needs file (a name ending in .md), title, date (YYYY-MM-DD) and model."
                    )
                    continue
                file, title, day, model = named
                try:
                    if left <= 0:
                        raise ResourceError("The records together exceed their size limit", 413)
                    content = reader.read(f"{FOLDER}/{file}", limit=min(MAX_RECORD_BYTES, left))
                    left -= len(content)
                    text = content.decode("utf-8")
                except ResourceError as error:
                    why = {404: "is not there", 413: "is too large"}.get(error.status, "cannot be read")
                    problems.append(f"Record {number}: {FOLDER}/{file} {why}.")
                except UnicodeDecodeError:
                    problems.append(f"Record {number}: {FOLDER}/{file} is not UTF-8 text.")
                else:
                    records.append(AiReview(title, day, model, to_html(text)))
    except ResourceError as error:
        problems.append(f"The project cannot be read: {error}")
    for problem in problems:
        _log.warning("%s, ai_reviews: %s", CONFIG, problem)
    return records, problems
