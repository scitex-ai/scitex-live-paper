"""Core handlers — ``ping`` and ``bundle-info``.

Both return plain mappings; the dispatcher wraps them in ``JsonResponse``.

``bundle_info`` goes through :func:`scitex_live_paper._django.services.get_bundle_state`,
which goes through ``scitex_live_paper.bundle.load()``. The handler does
not parse ``claims.json`` directly — that would re-document the upstream
claim schema, which is the one thing this package must never do.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ...evidence.live_check import normalize_levels, normalize_triggers
from ...evidence.source_version import read_source_version
from ..._paper_version import recorded_paper_version
from ..services import get_request_bundle_state


def ping(request) -> Mapping[str, Any]:
    """Liveness probe.

    Used by the SPA shell at boot to confirm the API base is reachable.
    """
    return {"ok": True, "app": "scitex-live-paper"}


def bundle_info(request) -> Mapping[str, Any]:
    """Summary of the bundle pinned by ``SCITEX_LIVE_PAPER_BUNDLE``.

    Returns:

    - ``claim_count`` — number of claims in ``claims.json``
    - ``schema`` — the ``"schema"`` key carried by ``claims.json``
      (owned upstream by the claim registry; mirrored here, never validated)
    - ``manuscript`` — filename of ``manuscript.pdf`` or ``.tex``
    - ``documents`` — the PDFs the reader shows, ``[{"doc_type",
      "name"}]``: ``manuscript`` and, when bundled, ``supplementary``
    - ``dag_present`` — whether ``dag.mmd`` was non-empty
    - ``bundle_path`` — resolved absolute path of the loaded bundle
    - ``paper_state`` — render-time lifecycle metadata: ``stage``,
      ``header_label``, ``journal``, ``doi``, ``accepted_at``,
      ``pinned_commit``, ``show_verification_badge``,
      ``re_verify_enabled``. Drives the embed-mode SPA chrome.
    """
    state = get_request_bundle_state(request)
    bundle = state.bundle
    manuscript_name = (
        bundle.manuscript_path.name if bundle.manuscript_path is not None else None
    )
    ps = bundle.paper_state

    # M4: paper-level re-review badge — surfaced when a host has
    # injected a `BundleContext.re_review_badge` via
    # `mount(resolver=...)`. The badge itself is authored by
    # `scitex-agentic-journal`; this package just transports it through
    # to the SPA. Absent → field is null + SPA hides the badge entirely.
    context = getattr(request, "live_paper_context", None)
    re_review_badge = getattr(context, "re_review_badge", None) if context else None
    # The paper's version, when the bundle or the host states it in full: the
    # same record, and so the same label, as on the page.
    paper_version = recorded_paper_version(
        getattr(context, "paper_version", None), ps, bundle.root
    )

    return {
        # When the reader re-checks its sources (live-status.js); the host's
        # BundleContext.live_check_triggers, or open/visible/focus/button.
        "live_check_triggers": normalize_triggers(
            getattr(context, "live_check_triggers", None) if context else None
        ),
        # Levels 1-4 the 再確認 button may ask for (default 1 and 2).
        "live_check_levels": normalize_levels(
            getattr(context, "live_check_levels", None) if context else None
        ),
        # The bundle's source-version.json (commit, sentence, history link), or null.
        "source_version": read_source_version(bundle.root),
        "claim_count": state.claim_count,
        "schema": bundle.schema_version,
        "manuscript": manuscript_name,
        # The PDFs the reader can switch between (api/pdf?doc_type=...).
        "documents": [
            {"doc_type": doc_type, "name": bundle.document_path(doc_type).name}
            for doc_type in bundle.documents
        ],
        "dag_present": bool(bundle.dag.strip()),
        "bundle_path": str(state.bundle_path),
        "paper_version": paper_version.to_dict() if paper_version is not None else None,
        "paper_state": {
            "stage": ps.stage,
            "stage_stated": bundle.stage_stated,
            "header_label": ps.header_label(),
            "journal": ps.journal,
            "doi": ps.doi,
            "accepted_at": ps.accepted_at,
            "pinned_commit": ps.pinned_commit,
            "version": ps.version,
            "built_at": ps.built_at,
            "show_verification_badge": ps.show_verification_badge,
            "re_verify_enabled": ps.re_verify_enabled,
        },
        "re_review_badge": (
            {
                "status": re_review_badge.status,
                "last_reviewed_at": re_review_badge.last_reviewed_at,
                "reviewer": re_review_badge.reviewer,
                "log_url": re_review_badge.log_url,
                "notes": re_review_badge.notes,
            }
            if re_review_badge is not None
            else None
        ),
    }
