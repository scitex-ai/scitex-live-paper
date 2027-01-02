"""``api/comments`` — minimal anchored-comments provider (prompt-10 item 4).

Live Paper is the provider of rich PDF + overlay + comments + ports.
Overlay and ports already exist; comments land here: anchored notes
consumers (writer, agentic-journal) and readers attach to a claim, a
PDF region, or a quoted passage.

Endpoints
---------
``GET /api/comments``
    List the bundle's comments:: ``{schema, comments: [...], count}``.
    No sidecar yet → ``comments: []`` (HTTP 200, never 404).
``POST /api/comments``
    Append one comment. Body must be a mapping with a ``comment``
    mapping::

        {"comment": {"body": "...", "target": {"claim_id": "..."},
                     "author": "...", "kind": "..."}}

    ``body`` (non-empty string) and ``target`` are required.
    ``target`` takes exactly one anchor shape:

    - ``{"claim_id": "<id>"}``
    - ``{"page": <1-based int>}`` or a page with ``"bbox": [x0, y0, x1, y1]``
    - ``{"quote": "<passage>"}``

    ``author`` / ``kind`` are optional strings. The server stamps
    ``id`` (``c_<uuid8>``) and ``created_at`` (UTC ISO-8601).

Comments persist as ``live-paper-comments.json`` in the pinned bundle
directory (same sidecar convention as the event-log handler): an
envelope ``{schema: "scitex-live-paper.comments/v1", comments: [...]}``
written on every POST. The bundle cache invalidates on
``claims.json`` mtime only, so sidecar writes never thrash it. Posting needs
write access to the paper's project and the page's CSRF token.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

import scitex_logging as slogging

try:
    from django.http import HttpResponse, JsonResponse
except ImportError as exc:  # pragma: no cover - defensive
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[server]'"
    ) from exc

from ..._comments import (
    COMMENTS_FILENAME,
    COMMENTS_SCHEMA,
    append_comment,
    encoded_size,
    new_comment,
    read_comments,
    validate_comment,
)
from .._bundle_files import bundle_folder_to_write
from ..services import get_request_bundle_state

log = slogging.getLogger(__name__)

__all__ = [
    "COMMENTS_SCHEMA",
    "COMMENTS_FILENAME",
    "handle_comments",
    "validate_comment",
]

def _bundle_dir(request):
    return get_request_bundle_state(request).bundle_path


def _read_sidecar(request) -> list[dict[str, Any]]:
    state = get_request_bundle_state(request)
    if state.article is not None and not state.article.complete:
        return []
    return read_comments(state.bundle_path)


def handle_comments(request) -> HttpResponse:
    """List (GET) or append (POST) anchored comments."""
    if request.method == "GET":
        comments = _read_sidecar(request)
        return JsonResponse(
            {"schema": COMMENTS_SCHEMA, "comments": comments, "count": len(comments)}
        )
    if request.method != "POST":
        return JsonResponse(
            {"error": "method not allowed; use GET to list, POST to add"},
            status=405,
        )
    body = _parse_json_body(request)
    if not isinstance(body, Mapping):
        return JsonResponse(
            {"error": "request body must be a JSON object"},
            status=400,
        )
    stored, error = validate_comment(body.get("comment"))
    if error is not None:
        return JsonResponse({"error": error}, status=400)
    assert stored is not None
    user = getattr(request, "user", None)
    if "author" not in stored and getattr(user, "is_authenticated", False):
        stored = {**stored, "author": user.get_username()}
    comment = new_comment(stored)
    try:
        with bundle_folder_to_write(
            request, _bundle_dir(request), encoded_size(comment)
        ) as folder:
            count = append_comment(folder, comment)
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    log.info("[comments] stored %s (%d total)", comment["id"], count)
    return JsonResponse({"ok": True, "comment": comment, "count": count})


def _parse_json_body(request) -> Any:
    """Lenient JSON body parser. Returns ``None`` on empty / malformed."""
    if not request.body:
        return None
    try:
        return json.loads(request.body)
    except json.JSONDecodeError:
        return None
