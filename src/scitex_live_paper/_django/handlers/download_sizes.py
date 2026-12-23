"""``api/download-sizes`` — how big the paper's file downloads are, for the menu.

The reader's download button and menu show each download's size. The PDFs
are files: their sizes are read from disk (exact). The highlighted-PDF exports
are made in the browser from the PDF: their size is about the PDF's
(``exact: false``, shown with "≈"). The generated downloads -- the one-file
reader and the evidence bundle -- are sized by their own endpoints
(``single-file.html?measure=1``, ``bundle.zip?measure=1``): built once (or
taken from the snapshot cache) with the very request the download sends, so
the size is that file's, byte for byte. Access is the reader's own.

Response: ``{"pdf": {"bytes": n, "exact": true}, "supplementary": {...} | null,
"pdf_exports": {"bytes": n, "exact": false}}``.
"""

from __future__ import annotations

import os

try:
    from django.http import HttpResponse, JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from .._bundle_files import open_bundle_file
from .._evidence_files import ResourceError
from ..services import get_request_bundle_state

__all__ = ["DOWNLOAD_SIZES_ENDPOINT", "handle_download_sizes"]

DOWNLOAD_SIZES_ENDPOINT = "api/download-sizes"


def _file(path) -> dict | None:
    if path is None:
        return None
    try:
        with open_bundle_file(path) as stream:
            return {"bytes": os.fstat(stream.fileno()).st_size, "exact": True}
    except ResourceError:
        return None


def handle_download_sizes(request) -> HttpResponse:
    """Sizes of the paper's PDF downloads (bytes), exact or marked approximate."""
    if request.method not in {"GET", "HEAD"}:
        response = HttpResponse("Method not allowed", status=405)
        response["Allow"] = "GET, HEAD"
        return response
    bundle = get_request_bundle_state(request).bundle
    pdf = _file(bundle.document_path("manuscript"))
    response = JsonResponse(
        {
            "pdf": pdf,
            "supplementary": _file(bundle.document_path("supplementary")),
            # Made in the browser from the PDF: about its size, never exact.
            "pdf_exports": {"bytes": pdf["bytes"], "exact": False} if pdf else None,
        }
    )
    response["Cache-Control"] = "private, no-store"
    return response
