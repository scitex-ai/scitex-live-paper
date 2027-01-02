#!/usr/bin/env python3
"""Anchored comments of a paper: validation and the bundle sidecar (no Django).

Shared by the viewer's ``api/comments`` handler and the Web API
(``live-paper.comments.*``), so both read and write the same file the same
way. Comments live in ``live-paper-comments.json`` inside the bundle
directory as ``{schema: "scitex-live-paper.comments/v1", comments: [...]}``.

A comment targets exactly one anchor: ``{"claim_id": ...}``,
``{"page": n}`` (optionally with ``"bbox": [x0, y0, x1, y1]``) or
``{"quote": ...}``; a page or region target may name the PDF it is on
(``"document": "supplementary"``; absent means the manuscript). The server stamps ``id`` (``c_<hex8>``) and
``created_at`` (UTC ISO-8601).
"""

from __future__ import annotations

import datetime
import json
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from scitex_sdk.files_below import (
    Root,
    exists_below,
    open_file_below,
    write_below,
)
from scitex_sdk.host import AccessError

from ._files._project_access import checks_project_files, open_article_file

#: Pinned sidecar schema.
COMMENTS_SCHEMA = "scitex-live-paper.comments/v1"
#: Sidecar filename inside the bundle directory.
COMMENTS_FILENAME = "live-paper-comments.json"
#: Longest comment body accepted (characters).
MAX_BODY_CHARS = 10_000
#: The bundle PDF a page or region comment is on (optional ``target.document``;
#: absent means the manuscript).
COMMENT_DOCUMENTS = ("manuscript", "supplementary")
#: Largest sidecar read (bytes); a larger one is not a comment file.
MAX_SIDECAR_BYTES = 16_777_216


def _is_bbox(value: Any) -> bool:
    return (
        isinstance(value, (list, tuple))
        and len(value) == 4
        and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in value)
    )


def validate_comment(candidate: Any) -> tuple[Mapping[str, Any] | None, str | None]:
    """``(stored_fields, None)`` for a valid comment, else ``(None, message)``.

    The caller stamps ``id`` and ``created_at``.
    """
    if not isinstance(candidate, Mapping):
        return None, "'comment' must be a JSON object"
    body = candidate.get("body")
    if not isinstance(body, str) or not body.strip():
        return None, "'comment.body' is required and must be a non-empty string"
    if len(body) > MAX_BODY_CHARS:
        return None, f"'comment.body' is longer than {MAX_BODY_CHARS} characters"
    target = candidate.get("target")
    if not isinstance(target, Mapping):
        return None, "'comment.target' is required and must be a JSON object"
    claim_id = target.get("claim_id")
    page = target.get("page")
    bbox = target.get("bbox")
    quote = target.get("quote")
    shapes = [
        isinstance(claim_id, str) and bool(claim_id.strip()),
        isinstance(page, int)
        and not isinstance(page, bool)
        and page >= 1
        and ("bbox" not in target or _is_bbox(bbox)),
        isinstance(quote, str) and bool(quote.strip()),
    ]
    if sum(bool(s) for s in shapes) != 1:
        return (
            None,
            "'comment.target' needs exactly one anchor: "
            "{claim_id} | {page, optional bbox} | {quote}",
        )
    if "document" in target and target["document"] not in COMMENT_DOCUMENTS:
        return (
            None,
            f"'comment.target.document' must be one of {list(COMMENT_DOCUMENTS)}",
        )
    for key in ("author", "kind"):
        if key in candidate and not isinstance(candidate[key], str):
            return None, f"'comment.{key}' must be a string when present"
    stored: dict[str, Any] = {"body": body.strip(), "target": dict(target)}
    for key in ("author", "kind"):
        if isinstance(candidate.get(key), str) and candidate[key].strip():
            stored[key] = candidate[key].strip()
    return stored, None


def sidecar_path(bundle_dir: str | Path) -> Path:
    return Path(bundle_dir) / COMMENTS_FILENAME


def read_comments(bundle_dir: Root) -> list[dict[str, Any]]:
    """The bundle's comments, oldest first; ``[]`` when none or unreadable.

    *bundle_dir* is the bundle's folder: its path, or the open folder
    :func:`~scitex_live_paper._files._project_folder.open_project_folder` gives. A
    sidecar that is a link is never followed (``[]``).
    """
    try:
        opener = (
            open_article_file(sidecar_path(bundle_dir))
            if checks_project_files() and isinstance(bundle_dir, (str, Path))
            else open_file_below(bundle_dir, COMMENTS_FILENAME)
        )
        with opener as stream:
            data = stream.read(MAX_SIDECAR_BYTES + 1)
        if len(data) > MAX_SIDECAR_BYTES:
            return []
        payload = json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError, AccessError):
        return []
    if not isinstance(payload, Mapping) or payload.get("schema") != COMMENTS_SCHEMA:
        return []
    comments = payload.get("comments")
    if not isinstance(comments, list):
        return []
    return [dict(c) for c in comments if isinstance(c, Mapping)]


def new_comment(stored: Mapping[str, Any]) -> dict[str, Any]:
    """``stored`` (from :func:`validate_comment`) with its id and time."""
    return {
        "id": f"c_{uuid.uuid4().hex[:8]}",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        **stored,
    }


def encoded_size(comment: Mapping[str, Any]) -> int:
    """Bytes ``comment`` adds to the sidecar (for a storage check)."""
    return len(json.dumps(comment, indent=2).encode("utf-8")) + 4


def append_comment(bundle_dir: Root, comment: Mapping[str, Any]) -> int:
    """Append ``comment`` to the sidecar; returns the new comment count.

    The file is replaced atomically (a reader never sees half a file), and a
    sidecar that is a link is refused with :class:`PermissionError` instead
    of being written through.
    """
    try:
        exists_below(bundle_dir, COMMENTS_FILENAME)
    except AccessError:
        raise PermissionError(f"{COMMENTS_FILENAME} is a link") from None
    comments = read_comments(bundle_dir)
    comments.append(dict(comment))
    text = json.dumps({"schema": COMMENTS_SCHEMA, "comments": comments}, indent=2)
    try:
        write_below(bundle_dir, COMMENTS_FILENAME, (text + "\n").encode("utf-8"))
    except AccessError as exc:
        raise PermissionError(str(exc)) from None
    return len(comments)


__all__ = [
    "COMMENTS_FILENAME",
    "COMMENTS_SCHEMA",
    "MAX_BODY_CHARS",
    "append_comment",
    "encoded_size",
    "new_comment",
    "read_comments",
    "sidecar_path",
    "validate_comment",
]

# EOF
