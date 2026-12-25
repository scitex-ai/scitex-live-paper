"""Handler registry for the live-paper SPA dispatcher.

The ``HANDLERS`` mapping is the *single source of truth* for what the
``<path:endpoint>`` catch-all in ``views.api_dispatch`` will route.

- ``api/ping``         — liveness probe
- ``api/bundle-info``  — bundle summary + paper_state
- ``api/claims``       — full claim list + re_verify_enabled flag (SPA sidebar)
- ``api/dashboard``    — merged boot payload (bundle-info + claims)
                         so the SPA can boot in one round-trip
- ``api/pdf``          — bundle manuscript PDF bytes (ported from
                         ``scitex_writer/_django/handlers/compile.py:handle_pdf``;
                         see ``docs/research/writer-pdf-viewer-findings.md``)
- ``ai-reviews.html``  — the reviews an AI wrote, when the authors name them
- ``claim.json``       — one claim from the versioned review packet
- ``api/dag``          — bundle ``dag.mmd`` mermaid source for the SPA
                         DAG pane (JSON 404 when the bundle ships none)
- ``api/claim/verify``  — M2 re-verify endpoint (asks the evidence provider
                          via ``scitex_live_paper.evidence``; pinned_commit is
                          metadata; degrades gracefully with no provider)
- ``api/claims/verify`` — M2 bulk re-verify (one provider report, per-claim
                         envelopes; one bad claim doesn't 500 the sweep)
- ``api/event-log`` — CCT 3000 archive sidecar persist (POST a validated
                        ``scitex-live-paper.event-log/v1`` sidecar; stored
                        verbatim as ``live-paper-events.json`` in the bundle
                        directory next to ``manuscript.pdf``)
- ``api/comments``  — anchored-comments provider (GET lists the
                        ``live-paper-comments.json`` sidecar; POST appends
                        one validated comment anchored to a claim id,
                        a page+bbox region, or a quoted passage)

Extend this dict when new endpoints land; do NOT inline endpoint
logic in ``views.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Dict

from .ai_reviews import handle_ai_reviews
from .claims import handle_claims
from .comments import handle_comments
from .core import bundle_info, ping
from .coverage import handle_claim_coverage
from .dag import handle_dag
from .dashboard import handle_dashboard
from .event_log import handle_event_log
from .live_status import handle_live_status
from .evidence_pages import (
    handle_claim_json,
    handle_evidence_asset,
    handle_graph,
    handle_paper,
    handle_review_json,
    handle_review_text,
)
from .evidence_preview import handle_evidence_preview
from .pdf import handle_pdf
from .bundle_zip import handle_bundle_zip
from .download_sizes import handle_download_sizes
from .single_file import handle_single_file
from .reverify import handle_reverify, handle_reverify_all
from .supports import handle_claim_supports

HandlerFn = Callable[..., object]

# fmt: off
HANDLERS: dict[str, HandlerFn] = {
    "paper.html":         handle_paper,
    "ai-reviews.html":    handle_ai_reviews,
    "single-file.html":   handle_single_file,
    "bundle.zip":         handle_bundle_zip,
    "graph.html":         handle_graph,
    "preview.json":       handle_evidence_preview,
    "claim.json":         handle_claim_json,
    "review.json":        handle_review_json,
    "review.txt":         handle_review_text,
    "assets":             handle_evidence_asset,
    "api/ping":           ping,
    "api/bundle-info":    bundle_info,
    "api/claims":         handle_claims,
    "api/claim-coverage": handle_claim_coverage,
    "api/claim-supports": handle_claim_supports,
    "api/dashboard":      handle_dashboard,
    "api/pdf":            handle_pdf,
    "api/download-sizes": handle_download_sizes,
    "api/dag":            handle_dag,
    "api/claim/verify":   handle_reverify,
    "api/claims/verify":  handle_reverify_all,
    "api/event-log":      handle_event_log,
    "api/live-status":    handle_live_status,
    "api/comments":       handle_comments,
}
# fmt: on

__all__ = [
    "HANDLERS",
    "bundle_info",
    "handle_claims",
    "handle_dag",
    "handle_dashboard",
    "handle_event_log",
    "handle_live_status",
    "handle_pdf",
    "handle_reverify",
    "handle_reverify_all",
    "ping",
]
