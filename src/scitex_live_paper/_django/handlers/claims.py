"""``api/claims`` — list of claims for the SPA sidebar.

Returns the bundle's claim list in JSON form so the SPA's claims
sidebar (M2 Re-verify button surface) doesn't have to round-trip
through ``bundle-info``'s catch-all summary. Mirrors what the
static-site claims renderer (``_renderer/claims.py``) emits, but
through the live Django mount + ``request.live_paper_context``
(PR #27) so multi-tenant hub deployments work without per-handler
branching.

Schema ownership boundary unchanged: this handler is a thin
projection of ``bundle.claims`` (which is itself a mirror of
the upstream ``claims.json`` records). We do NOT re-document or extend the claim
schema.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from ..._renderer._figure_claims import caption_before, figure_label
from .._evidence_files import ResourceError, ResourceReader
from .._host_links import host_file_links
from ..services import get_request_bundle_state
from ._citation_verification import read_citation_verification
from ._pdf_anchors import read_pdf_anchors

__all__ = ["handle_claims"]


def handle_claims(request) -> Mapping[str, Any]:
    """Return the bundle's claim list + paper-state re-verify flags.

    Response shape::

        {
          "claim_count": <int>,
          "re_verify_enabled": <bool>,        # from PaperState — gates the
                                              # Re-verify button visibility
          "pinned_commit": <str | null>,      # what re-verify pins against
          "claims": [
            {
              "claim_id":      "...",
              "file_path":     "...",
              "claim_type":    "figure" | "statistic" | "value" | "...",
              "claim_value":   "..." | null,
              "line_number":   <int> | null,
              "status":        "registered" | "verified" | "stale" | "contradicted",
              "source_session": "..." | null,
              "source_file":   "..." | null,
              "source_hash":   "..." | null,
              "registered_at": "..." | null,
              "verified_at":   "..." | null,
              "extras":        {...},         # forward-compat passthrough
              "links": {                      # only when the host links files
                "source_file": {"file": "<url>", "folder": "<url>"},
                "file_path":   {"file": "<url>", "folder": "<url>"}
              },
              "figure": {                     # figure claims only: reader text
                "label": "fig:<name>",        # from the stated \\ref{...}
                "caption": "..."              # plain text, when found
              }
            },
            ...
          ]
        }

    Forward-compatible: ``extras`` is the same passthrough slot
    ``bundle.Claim`` uses for unknown fields. The SPA shows what it
    understands and ignores the rest.

    ``links`` appears only when the host app supplies
    ``request.live_paper_evidence_links`` (a callable returning
    ``{"file", "folder"}`` URLs for a project-relative path) and the named
    file is a regular file inside the authorized root. Without a host, the
    SPA shows the paths as plain text.
    """
    state = get_request_bundle_state(request)
    bundle = state.bundle
    anchors = read_pdf_anchors(bundle)
    links = _claim_links(request, bundle)
    figures = _figure_text(request, bundle)

    return {
        "claim_count": len(bundle.claims),
        "citation_verification": read_citation_verification(bundle),
        "re_verify_enabled": bundle.paper_state.re_verify_enabled,
        "pinned_commit": bundle.paper_state.pinned_commit,
        "claims": [
            {
                "claim_id": c.claim_id,
                "file_path": c.file_path,
                "claim_type": c.claim_type,
                "claim_value": c.claim_value,
                "line_number": c.line_number,
                "status": c.status,
                "source_session": c.source_session,
                "source_file": c.source_file,
                "source_hash": c.source_hash,
                "registered_at": c.registered_at,
                "verified_at": c.verified_at,
                "extras": {**c.extras, "anchor": anchors[c.claim_id]}
                if c.claim_id in anchors
                else c.extras,
                **links(c),
                **figures(c),
            }
            for c in bundle.claims
        ],
    }


#: Claim fields naming a project file the host can open.
_LINKED_FIELDS = ("source_file", "file_path")


def _claim_links(request, bundle) -> Callable[[Any], Mapping[str, Any]]:
    """Per-claim ``{"links": {field: {file, folder}}}``, or ``{}`` per claim.

    See :func:`~scitex_live_paper._django._host_links.host_file_links` for
    when a path is linked.
    """
    link = host_file_links(request, bundle)
    if link is None:
        return lambda _claim: {}

    def for_claim(claim) -> Mapping[str, Any]:
        found = {field: link(getattr(claim, field)) for field in _LINKED_FIELDS}
        found = {field: urls for field, urls in found.items() if urls}
        return {"links": found} if found else {}

    return for_claim


#: Largest caption file read for a figure claim's caption.
_MAX_CAPTION_FILE_BYTES = 262_144  # 256 KiB


def _figure_text(request, bundle) -> Callable[[Any], Mapping[str, Any]]:
    """Per-claim ``{"figure": {"label", "caption"?}}`` for figure claims, else ``{}``.

    A figure claim states ``\\ref{fig:<name>}`` and is located at the
    figure's ``\\label`` line inside its caption. The caption is read from
    that location through the descriptor-rooted reader beneath the authorized
    root (the host's ``resource_root``, else the bundle); an unreadable or
    missing file leaves the caption out. Display only.
    """
    context = getattr(request, "live_paper_context", None)
    root = Path(getattr(context, "resource_root", None) or bundle.root)

    def for_claim(claim) -> Mapping[str, Any]:
        if claim.claim_type != "figure":
            return {}
        label = figure_label(claim.claim_value)
        if label is None:
            return {}
        figure: dict[str, Any] = {"label": label}
        name = claim.file_path
        if isinstance(name, str) and name and not Path(name).is_absolute():
            try:
                with ResourceReader(root) as reader:
                    raw = reader.read(name, limit=_MAX_CAPTION_FILE_BYTES)
                caption = caption_before(raw.decode("utf-8"), claim.line_number)
            except (ResourceError, UnicodeDecodeError):
                caption = None
            if caption:
                figure["caption"] = caption
        return {"figure": figure}

    return for_claim
