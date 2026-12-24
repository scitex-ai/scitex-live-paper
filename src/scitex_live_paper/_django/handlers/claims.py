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
from ..._renderer._writer_figures import (
    caption_dir,
    is_body,
    is_figure_caption,
    number_figures,
)
from .._evidence_files import ResourceError, ResourceReader
from .._host_links import host_file_links
from ...evidence._present import present_before
from ..services import get_request_bundle_state
from ._citation_claims import read_citation_claims
from ._citation_verification import read_citation_verification
from ._claim_legend import read_claim_legend
from ._source_page import FIELD, source_pages

__all__ = ["handle_claims"]


def handle_claims(request) -> Mapping[str, Any]:
    """Return the bundle's claim list + paper-state re-verify flags.

    Response shape::

        {
          "claim_count": <int>,
          "not_in_text_count": <int>,         # of those, known not to stand in
                                              # this version of the paper
          "re_verify_enabled": <bool>,        # from PaperState — gates the
                                              # Re-verify button visibility
          "pinned_commit": <str | null>,      # what re-verify pins against
          "citations": {                      # citation claims, counted apart
            "items": [{"cite_key", "status", "reference", "doi", "link",
                       "reason", "fields": [{"field", "entry", "source",
                       "match", "note"}], ...}],
            "counts": {"total", "verified", "suspect", "failed", "checked"},
            "summary": "K citations, M checked against their source" | null,
            "meanings": {"verified": "...", "suspect": "...", "failed": "..."}
          },
          "legend": {                         # the registry's palette, or {}
            "display_palette": {"<group>": "<hex>"},
            "display_groups": {"<status>": "<group>"},
            "statuses": [{"status", "label", "color", "meaning"}],
            "attribution": {"text", "url"}    # only when the bundle has one
          },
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
              "present":       {"state", "group", "say": {"en", "ja"}, ...},
                                              # the claim's one present state, before
                                              # anything was read again (evidence._present)
              "in_text":       true | false | null,  # stands in this version of
                                              # the paper; null: not known
              "links": {                      # only when the host links files
                "source_file": {"file": "<url>", "folder": "<url>"},
                "file_path":   {"file": "<url>", "folder": "<url>"}
              },
              "source_page": {                # only behind a host, when the claim names one
                "url": "/apps/<app>/...",     # a page of an app on the same site
                "app": "<app>",               # the app's name in that address
                "label": "..."                # plain text, at most 40 characters
              },
              "figure": {                     # figure claims only: reader text
                "label": "fig:<name>",        # from the stated \\ref{...}
                "caption": "...",             # plain text, when found
                "number": 1                   # "Figure 1", for a figure of a
              }                               # scitex-writer document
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
    links = _claim_links(request, bundle)
    pages = source_pages(request)
    figures = figure_text(request, bundle)
    legend = read_claim_legend(bundle)

    return {
        "claim_count": len(bundle.claims),
        "not_in_text_count": sum(c.in_text is False for c in bundle.claims),
        # The bundle's PDFs; a claim's place in the supplement is its
        # ``extras.supplementary_anchor`` (bundle.SUPPLEMENTARY_ANCHOR).
        "documents": list(bundle.documents),
        "citation_verification": read_citation_verification(bundle),
        # Citation claims (claims.json ``citations``, claim registry 1.7+):
        # their own kind, never among ``claims`` or ``claim_count``.
        "citations": read_citation_claims(bundle),
        "legend": legend,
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
                "producing_script": bundle.producing_script(c),
                "label": c.label,
                "source_hash": c.source_hash,
                "registered_at": c.registered_at,
                "verified_at": c.verified_at,
                # PDF anchors were applied by bundle.load() through the one
                # shared reader (scitex_live_paper._pdf_anchors).
                "extras": {k: v for k, v in c.extras.items() if k != FIELD},
                "in_text": c.in_text,
                # Before api/live-status has read the files again: never green.
                "present": present_before(c, legend.get("display_groups")),
                **links(c),
                **pages(c),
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


def figure_text(request, bundle) -> Callable[[Any], Mapping[str, Any]]:
    """Per-claim ``{"figure": {"label", "caption"?}}`` for figure claims, else ``{}``.

    A figure claim states ``\\ref{fig:<name>}`` and is located at the
    figure's ``\\label`` line inside its caption. The caption is read from
    that location through the descriptor-rooted reader beneath the authorized
    root (the host's ``resource_root``, else the bundle); an unreadable or
    missing file leaves the caption out. A figure of a scitex-writer
    document (its caption file) also gets the number LaTeX gives it, counted
    as ``_writer_figures`` and the HTML manuscript count. Display only.
    """
    context = getattr(request, "live_paper_context", None)
    root = Path(getattr(context, "resource_root", None) or bundle.root)
    numbers: dict[str, int] | None = None

    def number(name: str) -> int | None:
        nonlocal numbers
        if not is_figure_caption(name):
            return None
        if numbers is None:
            numbers = _writer_figure_numbers(root, bundle.claims)
        return numbers.get(name)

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
            if found := number(name):
                figure["number"] = found
        return {"figure": figure}

    return for_claim


def _writer_figure_numbers(root: Path, claims) -> dict[str, int]:
    """``{caption path: N}`` for the writer documents the claims are located in.

    Lists each document's caption directory and reads the body files claims
    are located in (where ``\\scitexfig`` may place a figure), as the HTML
    manuscript does, through the descriptor-rooted reader. Unreadable files
    are left out.
    """
    files = {
        c.file_path
        for c in claims
        if isinstance(c.file_path, str)
        and c.file_path
        and not Path(c.file_path).is_absolute()
    }
    captions = {f for f in files if is_figure_caption(f)}
    bodies: dict[str, str] = {}
    try:
        with ResourceReader(root) as reader:
            for directory in sorted({d for f in files if (d := caption_dir(f))}):
                try:
                    captions.update(f"{directory}/{n}" for n in reader.names(directory))
                except ResourceError:
                    continue
            for name in sorted(f for f in files if is_body(f)):
                try:
                    raw = reader.read(name, limit=_MAX_CAPTION_FILE_BYTES)
                    bodies[name] = raw.decode("utf-8")
                except (ResourceError, UnicodeDecodeError):
                    continue
    except ResourceError:
        return {}
    return number_figures(captions, bodies)
