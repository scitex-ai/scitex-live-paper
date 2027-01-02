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

import io
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from django.http import FileResponse, HttpResponse, JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from scitex_live_paper._renderer._figure_claims import figure_name
from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

from ..._files._project_access import checks_project_files
from .._bundle_files import copy_bundle_file
from .._evidence_files import ResourceError
from .._evidence_request import request_evidence
from ..services import get_request_bundle_state
from ._snapshot_cache import bundle_signature, cached_bytes, wants_measure
from ._snapshot_name import snapshot_name
from .claims import figure_text

__all__ = ["SINGLE_FILE_ENDPOINT", "handle_single_file", "single_file_bytes"]

#: endpoint name beside ``paper.html`` / ``review.json``
SINGLE_FILE_ENDPOINT = "single-file.html"


def _package_version() -> str:
    """This package's version: a new release renders the file anew."""
    from scitex_live_paper import __version__

    return __version__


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
    measure = wants_measure(request)
    bundle = get_request_bundle_state(request).bundle
    pdf = bundle.manuscript_path
    if pdf is None or not Path(pdf).is_file():
        return JsonResponse({"error": "manuscript PDF not found"}, status=404)
    body = single_file_bytes(request, bundle)
    if measure:
        # The download menu's size: this very file, built once and cached.
        response = JsonResponse({"bytes": len(body), "exact": True})
        response["Cache-Control"] = "private, no-store"
        return response
    # Streamed, not a plain HttpResponse: a host's HTML-rewriting middleware
    # (a site dock or header appended before ``</body>``) skips streaming
    # responses, so the offline file is exactly the one built and sized.
    response = FileResponse(
        io.BytesIO(body),
        content_type="text/html; charset=utf-8",
        as_attachment=True,
        filename=snapshot_name(request, "html", bundle=bundle),
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def single_file_bytes(request, bundle) -> bytes:
    """The one-file reader for *request*'s paper: rendered once per paper
    version and evidence, then served from the snapshot cache."""
    # The host's record of the paper's version (from its repository), else
    # the bundle's state.yaml: the downloaded file names the version read.
    context = getattr(request, "live_paper_context", None)
    paper_version = getattr(context, "paper_version", None)
    review = _evidence_packet(request)
    figures = _figures(request, bundle)
    article = get_request_bundle_state(request).article if checks_project_files() else None

    def copy(source, target):
        if article is not None and source == bundle.root / "claims.json":
            target.write_text(article.claims_json(), encoding="utf-8")
        else:
            copy_bundle_file(source, target)

    def build() -> bytes:
        with TemporaryDirectory(prefix="live-paper-single-") as temporary:
            viewer = render_viewer(
                bundle,
                Path(temporary) / "site",
                review=review,
                figures=figures,
                paper_version=paper_version,
                copy=copy,
            )
            packed = pack_viewer(viewer.viewer_html, Path(temporary) / "single.html")
            return packed.path.read_bytes()

    # The same paper version with the same evidence is the same file: render
    # it once (per bundle commit and content), then serve it from the cache.
    if checks_project_files():
        return build()
    return cached_bytes(
        [
            "single-file",
            _package_version(),
            paper_version,
            bundle_signature(Path(bundle.root)),
            review,
            figures,
        ],
        ".html",
        build,
    )


# EOF
