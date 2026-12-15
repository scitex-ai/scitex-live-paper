"""``single-file.html`` — the reader as ONE html file to download.

The same PDF reader the hub shows (the static viewer: the manuscript PDF
with every claim anchor and its claim panel), with PDF.js, its worker, the
PDF and the claims embedded (:func:`scitex_live_paper._renderer.single_file.pack_viewer`).
It opens by double-click, offline, with no server, so a reader can keep or
mail the paper. Authorization is the bundle's own: the handler reads the
bundle through :func:`services.get_request_bundle_state`, exactly like
``api/pdf``.
"""

from __future__ import annotations

import re
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from django.http import HttpResponse, JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from scitex_live_paper._renderer._figure_claims import figure_name
from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

from .._evidence_files import ResourceError
from .._evidence_request import request_evidence
from ..services import get_request_bundle_state
from .claims import figure_text

__all__ = ["SINGLE_FILE_ENDPOINT", "handle_single_file"]

#: endpoint name beside ``paper.html`` / ``review.json``
SINGLE_FILE_ENDPOINT = "single-file.html"


def _file_name(request) -> str:
    """``<project>-live-paper.html`` (ASCII letters, digits, ``-`` and ``_`` only)."""
    project = (request.GET.get("project") or "").rstrip("/").rsplit("/", 1)[-1]
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", project).strip("-")
    return f"{stem}-live-paper.html" if stem else "live-paper.html"


def _evidence_packet(request):
    """The request's evidence packet (claim panel with state and graph), or
    ``None`` when the paper has no evidence report (claim fields only)."""
    try:
        return request_evidence(request)[1]
    except ResourceError:
        return None


def _figures(request, bundle) -> dict:
    """Figure claims named as the reader names them ("Figure 1"), as
    ``api/claims`` names them, so the file's panel never shows ``\\ref``."""
    figure_of = figure_text(request, bundle)
    out = {}
    for claim in bundle.claims:
        figure = figure_of(claim).get("figure")
        if figure:
            out[claim.claim_id] = {
                **figure,
                "name": figure_name(figure["label"], figure.get("number")),
            }
    return out


def handle_single_file(request) -> HttpResponse:
    """The reader with everything it loads embedded, as an attachment."""
    if request.method not in {"GET", "HEAD"}:
        response = HttpResponse("Method not allowed", status=405)
        response["Allow"] = "GET, HEAD"
        return response
    bundle = get_request_bundle_state(request).bundle
    pdf = bundle.manuscript_path
    if pdf is None or not Path(pdf).is_file():
        return JsonResponse({"error": "manuscript PDF not found"}, status=404)
    with TemporaryDirectory(prefix="live-paper-single-") as temporary:
        # The host's record of the paper's version (from its repository), else
        # the bundle's state.yaml: the downloaded file names the version read.
        context = getattr(request, "live_paper_context", None)
        viewer = render_viewer(
            bundle,
            Path(temporary) / "site",
            review=_evidence_packet(request),
            figures=_figures(request, bundle),
            paper_version=getattr(context, "paper_version", None),
        )
        packed = pack_viewer(viewer.viewer_html, Path(temporary) / "single.html")
        body = packed.path.read_bytes()
    response = HttpResponse(body, content_type="text/html; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{_file_name(request)}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


# EOF
