"""Serve the existing manuscript/evidence renderer through the authorized mount."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from django.conf import settings
    from django.http import HttpResponse, HttpResponseRedirect
except ImportError as exc:
    raise ImportError("Evidence pages require scitex-live-paper[server]") from exc

from scitex_live_paper._paper_version import resolve_paper_version
from scitex_live_paper._renderer._figure_claims import figure_name
from scitex_live_paper._renderer._values import display_value
from scitex_live_paper._renderer.dag import render_claim_graph
from scitex_live_paper._renderer.paper import manuscript_text_entries, render_paper
from scitex_live_paper._vendor import MERMAID_JS
from scitex_live_paper.bundle import BundleMissingError
from scitex_live_paper.evidence import find_claim, review_text, without_drawings
from scitex_live_paper.evidence._present_packet import with_present

from .. import services
from .._bundle_figures import request_figures
from .._evidence_files import (
    DEFAULT_MAX_TEXT_BYTES,
    ResourceError,
    ResourceReader,
    too_large,
)
from .._evidence_request import read_compiled_manuscript, request_evidence, resource_url
from .._ja import is_japanese
from .claims import figure_text
from .live_status import present_status

_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "connect-src 'self'; img-src 'self' data: blob:; font-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
)
#: For pages only (HTML): a host puts its own panel, such as a chat, into them as
#: a frame of the same site. What is not a page (JSON, text, assets) gets no frame.
_PAGE_CSP = f"{_CSP}; frame-src 'self'"


def _shown_value(request, claim_id):
    """The claim's value as the reader's pane shows it, or None.

    The pane shows the bundle's own claim (``claims.json``: its value as the
    manuscript states it, e.g. ``0.62``); the evidence report may carry the
    unrounded recorded value. The graph page shows the same text.
    """
    try:
        bundle = services.get_request_bundle_state(request).bundle
    except (BundleMissingError, RuntimeError):
        return None
    claim = next((c for c in bundle.claims if c.claim_id == claim_id), None)
    if claim is None:
        return None
    if figure := figure_text(request, bundle)(claim).get("figure"):
        return figure_name(figure["label"], figure.get("number"))
    return display_value(claim.claim_value, claim.extras.get("label"))


def _ships_pdf(request):
    """Whether the paper itself is a PDF the reader can open."""
    try:
        bundle = services.get_request_bundle_state(request).bundle
    except (BundleMissingError, RuntimeError):
        return False
    return bundle.manuscript_path.suffix.lower() == ".pdf"


def _paper_version(request):
    """The paper's own version for a served page: the same line as on the paper's page."""
    context = getattr(request, "live_paper_context", None)
    record = getattr(context, "paper_version", None)
    try:
        bundle = services.get_request_bundle_state(request).bundle
    except (BundleMissingError, RuntimeError):
        return resolve_paper_version(record)
    return resolve_paper_version(record, bundle.paper_state, bundle.root)


def _response(body, *, status=200, content_type="text/html; charset=utf-8"):
    response = _private_response(
        HttpResponse(body, status=status, content_type=content_type)
    )
    if content_type.startswith("text/html"):
        response["Content-Security-Policy"] = _PAGE_CSP
    return response


def _private_response(response):
    response["Cache-Control"] = "private, no-store"
    response["Vary"] = "Cookie, Authorization"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "same-origin"
    response["Content-Security-Policy"] = _CSP
    return response


def _as_it_holds_now(request, packet, language):
    """``(packet, whether files are still being read)``: every claim in its one present state."""
    try:
        status = present_status(request, wait=1.0)
    except (BundleMissingError, RuntimeError, ResourceError):
        status = None  # nothing to look in: as of the record
    return with_present(packet, status, language), bool(status and status["pending"])


def _page(request, kind):
    if request.method not in {"GET", "HEAD"}:
        response = _response(
            "Method not allowed", status=405, content_type="text/plain"
        )
        response["Allow"] = "GET, HEAD"
        return response
    try:
        root, packet = request_evidence(request)
        if kind == "review.json":
            return _response(
                json.dumps(without_drawings(packet)), content_type="application/json"
            )
        if kind == "claim.json":
            claim_id = request.GET.get("claim_id")
            if not claim_id:
                return _response(
                    '{"error": "claim_id_required"}',
                    status=400,
                    content_type="application/json",
                )
            entry = find_claim(packet, claim_id)
            if entry is None:
                return _response(
                    '{"error": "claim_not_found"}',
                    status=404,
                    content_type="application/json",
                )
            return _response(
                json.dumps(
                    {
                        "schema": packet["schema"],
                        "schema_version": packet["schema_version"],
                        "claim": entry,
                    }
                ),
                content_type="application/json",
            )
        inline_paper = kind == "paper.html" and request.GET.get("inline") == "1"
        # The pages people read say what holds now; review.json and claim.json are the record.
        ours = is_japanese() and (kind == "graph.html" or inline_paper)
        packet, pending = _as_it_holds_now(request, packet, "ja" if ours else "en")
        if kind == "review.txt":
            return _response(
                review_text(packet), content_type="text/plain; charset=utf-8"
            )

        def asset(name):
            return resource_url(request, "assets", name=name)

        paper_url = resource_url(request, "paper.html")
        with TemporaryDirectory(prefix="live-paper-request-") as temporary:
            if kind == "graph.html":
                entry = find_claim(packet, request.GET.get("claim_id", ""))
                if entry is None:
                    raise ResourceError("Registered claim not found", 404)
                page = render_claim_graph(
                    entry,
                    temporary,
                    viewer_url=paper_url,
                    claims_url=paper_url,
                    paper_url=paper_url,
                    asset_url=asset,
                    stated_display=_shown_value(request, entry["claim_id"]),
                    language="ja" if is_japanese() else "en",
                    paper_version=_paper_version(request),
                )
            else:
                article = services.get_request_bundle_state(request).article
                if article is not None and not article.complete:
                    raise ResourceError("Manuscript HTML is unavailable", 404)
                limit = getattr(
                    settings, "SCITEX_LIVE_PAPER_MAX_TEXT_BYTES", DEFAULT_MAX_TEXT_BYTES
                )
                with ResourceReader(root) as reader:
                    compiled_html = read_compiled_manuscript(reader, limit)
                    if compiled_html is None and not manuscript_text_entries(packet):
                        bundle = services.get_request_bundle_state(request).bundle
                        if (
                            not inline_paper
                            and bundle.manuscript_path.suffix.lower() == ".pdf"
                        ):
                            return _private_response(
                                HttpResponseRedirect(resource_url(request, ""))
                            )
                        raise ResourceError(
                            "No registered manuscript text is available", 404
                        )
                    remaining = limit

                    def read_text(name):
                        nonlocal remaining
                        if type(remaining) is int and remaining <= 0:
                            raise too_large(
                                "Manuscript text exceeds its size limit",
                                limit=limit,
                                size=None,
                            )
                        try:
                            content = reader.read(name, limit=remaining)
                            remaining -= len(content)
                            return content.decode("utf-8")
                        except UnicodeDecodeError:
                            raise ResourceError(
                                "Manuscript text must be UTF-8", 400
                            ) from None

                    def list_names(directory):
                        try:
                            return reader.names(directory)
                        except ResourceError:
                            return []

                    result = render_paper(
                        packet,
                        temporary,
                        claims_url=paper_url,
                        read_text=read_text,
                        asset_url=asset,
                        inline=inline_paper,
                        compiled_html=compiled_html,
                        figures=request_figures(request),
                        list_names=list_names,
                        paper_version=_paper_version(request),
                        # The page of its own is in English throughout; the
                        # view inside the reader speaks the reader's language.
                        language="ja" if inline_paper and is_japanese() else "en",
                        paper_pdf=_ships_pdf(request),
                    )
                if result is None:
                    raise ResourceError(
                        "No registered manuscript text is available", 404
                    )
                page = result.paper_html
            response = _response(page.read_bytes())
            if pending:  # large files are still being read: look again
                response["Refresh"] = "3"
            if inline_paper:
                response["X-Frame-Options"] = "SAMEORIGIN"
            return response
    except ResourceError as error:
        if kind.endswith(".json"):
            # The reader reads these: a JSON body carries the size limit.
            return _response(
                json.dumps(error.payload()),
                status=error.status,
                content_type="application/json",
            )
        return _response(
            str(error), status=error.status, content_type="text/plain; charset=utf-8"
        )
    except BundleMissingError:
        return _response(
            "Paper bundle not found", status=404, content_type="text/plain"
        )


def handle_paper(request):
    return _page(request, "paper.html")


def handle_graph(request):
    return _page(request, "graph.html")


def handle_review_json(request):
    return _page(request, "review.json")


def handle_claim_json(request):
    return _page(request, "claim.json")


def handle_review_text(request):
    return _page(request, "review.txt")


def handle_evidence_asset(request):
    """Only installed package assets are eligible; no author paths are served."""
    from scitex_sdk.ui import get_static_dir

    if request.method not in {"GET", "HEAD"}:
        response = _response(
            "Method not allowed", status=405, content_type="text/plain"
        )
        response["Allow"] = "GET, HEAD"
        return response
    renderer = Path(__file__).parents[2] / "_renderer" / "assets"
    assets = {
        "assets/" + name: renderer / name
        for name in (
            "ai-reviews.css",
            "claims.css",
            "support.css",
            "paper.css",
            "claim-panel.css",
            "paper-panel.js",
            "paper.js",
            "dag.css",
            "dag.js",
            "graph-controls.js",
            "graph-figure.js",
            "graph-layout.js",
            "host-cover.js",
            "sdk-header-slot.js",
            "file-url-notice.js",
        )
    }
    assets.update(
        {
            "assets/mermaid/mermaid.min.js": MERMAID_JS,
            "assets/sdk-app-header.css": get_static_dir() / "css/app/app-header.css",
            "assets/sdk-app-header.js": get_static_dir() / "js/app/app-header.js",
        }
    )
    path = assets.get(request.GET.get("name", ""))
    if path is None:
        return _response("Paper asset not found", status=404, content_type="text/plain")
    try:
        content = path.read_bytes()
    except OSError:
        return _response(
            "Paper asset is unavailable", status=503, content_type="text/plain"
        )
    content_type = "text/css" if path.suffix == ".css" else "text/javascript"
    return _response(content, content_type=content_type + "; charset=utf-8")
