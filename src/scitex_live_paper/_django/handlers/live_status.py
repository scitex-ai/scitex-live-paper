"""``api/live-status`` — every claim re-checked against its source, now.

The reader asks on open and then every so often (and when its tab comes back
into view); see :mod:`scitex_live_paper.live_check` for the states. The
answer is cheap to repeat: file digests are kept per worker until a file
changes, and the response's ``digest`` lets the reader re-draw only when
something changed.

Authority: the bundle root, and the host's ``resource_root`` (the project the
paper was built from) when the host gives one. The provider's evidence report
is the host's snapshot, else the bundle's ``evidence-report.json`` read now.
The host may also give ``rebuild_url``: where the reader's "Rebuild" button
asks for a new paper version from the newer sources (the host builds it as a
new version; this paper is never overwritten).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

try:
    from django.conf import settings
except ImportError as exc:  # pragma: no cover - the [server] extra
    raise ImportError("api/live-status requires scitex-live-paper[server]") from exc

import scitex_logging as slogging

from ...live_check import check_claims
from .._evidence_files import DEFAULT_MAX_REPORT_BYTES, ResourceError
from .._evidence_request import read_report
from ..services import get_request_bundle_state

log = slogging.getLogger(__name__)

__all__ = ["handle_live_status"]


def _report(context, bundle) -> Mapping[str, Any] | None:
    snapshot = getattr(context, "evidence_report", None)
    if snapshot is not None:
        return snapshot
    limit = getattr(settings, "SCITEX_LIVE_PAPER_MAX_REPORT_BYTES", DEFAULT_MAX_REPORT_BYTES)
    try:
        return read_report(bundle.root, limit)
    except ResourceError as error:
        if error.status != 404:
            log.warning("live-status: evidence report not read: %s", error)
        return None


def handle_live_status(request) -> Mapping[str, Any]:
    """Return :func:`~scitex_live_paper.live_check.check_claims` for this paper.

    Response: the ``scitex-live-paper.live-status/v1`` record plus
    ``rebuild_url`` (the host's, or null).
    """
    context = getattr(request, "live_paper_context", None)
    bundle = get_request_bundle_state(request).bundle
    status = check_claims(
        bundle,
        project_root=getattr(context, "resource_root", None),
        report=_report(context, bundle),
    )
    status["rebuild_url"] = getattr(context, "rebuild_url", None)
    return status
