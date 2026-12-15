"""``bundle.zip`` — the paper's evidence bundle as one zip, for verifiers.

What a verifier needs to check the paper without the hub: the manuscript PDF
(and the supplementary PDF when the paper has one) with their anchor and
citation sidecars, ``claims.json``, the evidence report and the figures --
the same members as the REST download (``live-paper.papers.download``,
``format=bundle``). Authorization is the bundle's own: the handler reads the
bundle through :func:`services.get_request_bundle_state`, exactly like
``api/pdf``. Named ``<project>_<date>_<commit>.zip``.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from tempfile import SpooledTemporaryFile

try:
    from django.http import FileResponse, HttpResponse, JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from scitex_live_paper._rest._handlers import _archive_members

from ..services import get_request_bundle_state
from ._snapshot_name import snapshot_name

__all__ = ["BUNDLE_ZIP_ENDPOINT", "handle_bundle_zip"]

BUNDLE_ZIP_ENDPOINT = "bundle.zip"

#: Kept in memory up to this size, on disk beyond it.
_SPOOL = 32 * 1024 * 1024


def handle_bundle_zip(request) -> HttpResponse:
    """The bundle's files as one zip, as an attachment."""
    if request.method not in {"GET", "HEAD"}:
        response = HttpResponse("Method not allowed", status=405)
        response["Allow"] = "GET, HEAD"
        return response
    bundle = get_request_bundle_state(request).bundle
    root = Path(bundle.root)
    members = _archive_members(root)
    if not members:
        return JsonResponse({"error": "the paper has no bundle files"}, status=404)
    name = snapshot_name(request, "zip", bundle=bundle)
    folder = name[: -len(".zip")]
    body = SpooledTemporaryFile(max_size=_SPOOL)
    with zipfile.ZipFile(body, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member in members:
            archive.write(root / member, f"{folder}/{member}")
    body.seek(0)
    response = FileResponse(
        body, content_type="application/zip", as_attachment=True, filename=name
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
