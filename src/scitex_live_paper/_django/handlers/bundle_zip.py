"""``bundle.zip`` — the paper's evidence bundle as one zip, for verifiers.

What a verifier needs to check the paper without the hub: the manuscript PDF
(and the supplementary PDF when the paper has one) with their anchor and
citation sidecars, ``claims.json``, the evidence report and the figures --
the same members as the REST download (``live-paper.papers.download``,
``format=bundle``). Authorization is the bundle's own: the handler reads the
bundle through :func:`services.get_request_bundle_state`, exactly like
``api/pdf``. Named ``<project>_<date>_<commit>.zip``; built once per bundle
content and name, then served from the snapshot cache (so its size is known
exactly for the download menu, ``api/download-sizes``).
"""

from __future__ import annotations

import io
import os
import shutil
import time
import zipfile
from pathlib import Path

try:
    from django.http import FileResponse, HttpResponse, JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from scitex_live_paper._rest._handlers import _archive_members

from .._bundle_files import open_bundle_file
from ..services import get_request_bundle_state
from ._snapshot_cache import bundle_signature, cached_bytes, wants_measure
from ._snapshot_name import snapshot_name

__all__ = ["BUNDLE_ZIP_ENDPOINT", "bundle_zip_bytes", "handle_bundle_zip"]

BUNDLE_ZIP_ENDPOINT = "bundle.zip"


def bundle_zip_bytes(request, bundle) -> bytes | None:
    """The zip for *request*'s paper (``None`` when the bundle has no files)."""
    root = Path(bundle.root)
    members = _archive_members(root)
    if not members:
        return None
    folder = snapshot_name(request, "zip", bundle=bundle)[: -len(".zip")]

    def build() -> bytes:
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for member in members:
                with open_bundle_file(root / member) as stream:
                    modified = time.localtime(os.fstat(stream.fileno()).st_mtime)
                    # A zip's dates begin in 1980.
                    entry = zipfile.ZipInfo(
                        f"{folder}/{member}", max(modified[:6], (1980, 1, 1, 0, 0, 0))
                    )
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    entry.external_attr = 0o644 << 16
                    with archive.open(entry, "w") as out:
                        shutil.copyfileobj(stream, out)
        return body.getvalue()

    return cached_bytes(
        ["bundle-zip", folder, members, bundle_signature(root)], ".zip", build
    )


def handle_bundle_zip(request) -> HttpResponse:
    """The bundle's files as one zip, as an attachment."""
    if request.method not in {"GET", "HEAD"}:
        response = HttpResponse("Method not allowed", status=405)
        response["Allow"] = "GET, HEAD"
        return response
    measure = wants_measure(request)
    bundle = get_request_bundle_state(request).bundle
    body = bundle_zip_bytes(request, bundle)
    if body is None:
        return JsonResponse({"error": "the paper has no bundle files"}, status=404)
    if measure:
        # The download menu's size: this very zip, built once and cached.
        response = JsonResponse({"bytes": len(body), "exact": True})
        response["Cache-Control"] = "private, no-store"
        return response
    response = FileResponse(
        io.BytesIO(body),
        content_type="application/zip",
        as_attachment=True,
        filename=snapshot_name(request, "zip", bundle=bundle),
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
