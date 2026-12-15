"""``api/pdf`` — serve the bundle's manuscript PDF bytes.

Ported from ``scitex_writer/_django/handlers/compile.py:handle_pdf``
(see ``docs/research/writer-pdf-viewer-findings.md``). Writer's
version resolves a ``doc_type`` to a hard-coded relative path under
the project dir; a bundle ships a flat ``manuscript.pdf`` and,
optionally, ``supplementary.pdf`` (``Bundle.document_path``).

Boundary unchanged: handler reads the bundle via
:func:`services.get_request_bundle_state`, so the same code path works
under standalone (env-pinned) and hub-mounted
(:func:`scitex_live_paper.mount`) deployments.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from collections.abc import Mapping
from typing import Any

try:
    from django.http import FileResponse, HttpResponse, JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from ..services import get_request_bundle_state
from ._snapshot_name import snapshot_name

__all__ = ["handle_pdf"]


# Truthy values for the ``?download=...`` query string. Anything outside
# this set leaves the response inline (the PDF.js viewer streams it
# directly).
_DOWNLOAD_TRUTHY = frozenset({"1", "true", "yes", "on"})


def handle_pdf(request) -> HttpResponse:
    """Serve the bundle's PDF bytes.

    Query string:

    - ``doc_type`` — one of ``manuscript`` (default) /
      ``supplementary`` / ``revision``. ``supplementary`` is served
      when the bundle carries ``supplementary.pdf`` (404 otherwise);
      ``revision`` is not part of a bundle (404).
    - ``download`` — when truthy (``1`` / ``true`` / ``yes`` /
      ``on``), set ``Content-Disposition: attachment`` so browsers
      offer a download dialog instead of inline preview.

    Returns ``FileResponse`` with ``content_type="application/pdf"``,
    or a JSON 404 if the bundle's manuscript is missing.
    """
    doc_type = request.GET.get("doc_type", "manuscript")

    # A clean 400 for an unknown doc_type, so callers know it's not a
    # transient bundle issue.
    if doc_type not in {"manuscript", "supplementary", "revision"}:
        return JsonResponse(
            {"error": f"unknown doc_type: {doc_type!r}"},
            status=400,
        )

    state = get_request_bundle_state(request)
    bundle = state.bundle

    if doc_type == "revision":
        return JsonResponse(
            {
                "error": (
                    "doc_type='revision' is not part of a live-paper bundle "
                    "(it carries `manuscript` and, optionally, `supplementary`)"
                )
            },
            status=404,
        )

    pdf_path = bundle.document_path(doc_type)
    if pdf_path is None or not pdf_path.exists():
        name = "manuscript.pdf" if doc_type == "manuscript" else "supplementary.pdf"
        return JsonResponse(
            {"error": f"{name} not found in bundle"},
            status=404,
        )

    as_attachment = request.GET.get("download", "").strip().lower() in _DOWNLOAD_TRUTHY

    # The reader asks for the same URL on every visit; a content ETag lets the
    # browser keep the PDF and revalidate it (304) instead of downloading it
    # again. `private`: the bytes are scoped to the requesting user's bundle.
    etag = '"' + _content_hash(pdf_path) + '"'
    if etag in {
        tag.strip() for tag in request.headers.get("If-None-Match", "").split(",")
    }:
        response = HttpResponse(status=304)
    else:
        response = FileResponse(
            open(pdf_path, "rb"),
            content_type="application/pdf",
            # A download is named after the paper and its version
            # (``<project>_<date>_<commit>.pdf``); inline, the file's own name.
            filename=(
                snapshot_name(
                    request,
                    "pdf",
                    "" if doc_type == "manuscript" else doc_type,
                    bundle=bundle,
                )
                if as_attachment
                else pdf_path.name
            ),
            as_attachment=as_attachment,
        )
    response["ETag"] = etag
    response["Cache-Control"] = "private, no-cache"
    return response


#: Content hashes per (path, size, mtime), least recently used first.
_HASHES: OrderedDict[tuple[str, int, int], str] = OrderedDict()
_MAX_HASHES = 64


def _content_hash(path) -> str:
    """SHA-256 of *path*, cached per (path, size, mtime); at most 64 kept."""
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    if key in _HASHES:
        _HASHES.move_to_end(key)
        return _HASHES[key]
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    _HASHES[key] = digest.hexdigest()
    while len(_HASHES) > _MAX_HASHES:
        _HASHES.popitem(last=False)
    return _HASHES[key]
