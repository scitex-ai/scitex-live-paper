"""``api/download-sizes`` — how big each download of the paper is, for the menu.

The reader's download button and menu show each download's size. The PDFs
are files: their sizes are read from disk (exact). The one-file reader and the
evidence bundle are generated: with ``?generated=1`` (the menu asks when it is
first opened) they are built -- or taken from the snapshot cache, where the
build is kept for the download itself -- and their exact sizes returned. The
highlighted-PDF exports are made in the browser from the PDF: their size is
about the PDF's (``exact: false``, shown with "≈"). Access is the reader's own.

Response: ``{"pdf": {"bytes": n, "exact": true}, "supplementary": {...} | null,
"pdf_exports": {"bytes": n, "exact": false}, "html": {...}, "zip": {...}}``;
``html`` / ``zip`` are ``null`` unless ``generated`` was asked for.
"""

from __future__ import annotations

from pathlib import Path

try:
    from django.http import HttpResponse, JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from ..services import get_request_bundle_state
from .bundle_zip import bundle_zip_bytes
from .single_file import single_file_bytes

__all__ = ["DOWNLOAD_SIZES_ENDPOINT", "handle_download_sizes"]

DOWNLOAD_SIZES_ENDPOINT = "api/download-sizes"

_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _file(path) -> dict | None:
    if path is None or not Path(path).is_file():
        return None
    return {"bytes": Path(path).stat().st_size, "exact": True}


def handle_download_sizes(request) -> HttpResponse:
    """Sizes of the paper's downloads (bytes), exact or marked approximate."""
    if request.method not in {"GET", "HEAD"}:
        response = HttpResponse("Method not allowed", status=405)
        response["Allow"] = "GET, HEAD"
        return response
    bundle = get_request_bundle_state(request).bundle
    pdf = _file(bundle.document_path("manuscript"))
    sizes = {
        "pdf": pdf,
        "supplementary": _file(bundle.document_path("supplementary")),
        # Made in the browser from the PDF: about its size, never exact.
        "pdf_exports": {"bytes": pdf["bytes"], "exact": False} if pdf else None,
        "html": None,
        "zip": None,
    }
    if request.GET.get("generated", "").strip().lower() in _TRUTHY:
        if pdf is not None:
            sizes["html"] = {
                "bytes": len(single_file_bytes(request, bundle)),
                "exact": True,
            }
        body = bundle_zip_bytes(request, bundle)
        if body is not None:
            sizes["zip"] = {"bytes": len(body), "exact": True}
    response = JsonResponse(sizes)
    response["Cache-Control"] = "private, no-store"
    return response
