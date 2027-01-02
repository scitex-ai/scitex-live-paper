"""``api/live-status`` — every claim re-checked against its source, now.

The reader asks on open and then every so often (and when its tab comes back
into view); see :mod:`scitex_live_paper.evidence.live_check` for the states. The
answer is cheap to repeat: file digests are kept per worker until a file
changes, and the response's ``digest`` lets the reader re-draw only when
something changed.

Authority: the bundle root, and the host's ``resource_root`` (the project the
paper was built from) when the host gives one. The provider's evidence report
is the host's snapshot, else the bundle's ``evidence-report.json`` read now.
The provider's live report (values re-read from the current sources) is the
bundle's ``evidence-report.live.json``, read now; a host that gives
``live_url`` lets the reader ask the provider to rewrite it before each check.
The host may also give ``rebuild_url``: where the reader's "Rebuild" button
asks for a new paper version from the newer sources (the host builds it as a
new version; this paper is never overwritten).
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Mapping
from typing import Any

try:
    from django.conf import settings
except ImportError as exc:  # pragma: no cover - the [server] extra
    raise ImportError("api/live-status requires scitex-live-paper[server]") from exc

import scitex_logging as slogging

from ..._files._project_access import project_root
from ...evidence._file_state import MAX_FILE_BYTES, MAX_TOTAL_BYTES
from ...evidence.live_check import check_claims, normalize_levels
from .._evidence_files import DEFAULT_MAX_REPORT_BYTES, ResourceError, ResourceReader
from .._evidence_request import read_report
from ..services import get_request_bundle_state
from ._claim_legend import read_claim_legend

log = slogging.getLogger(__name__)

__all__ = ["LIVE_REPORT", "handle_live_status", "present_status"]

#: The provider's live report beside the frozen ``evidence-report.json``.
LIVE_REPORT = "evidence-report.live.json"

#: "Check again" reads every file anew, up to a gigabyte: once in this many seconds.
FULL_CHECK_SECONDS = 15


def _limit() -> int:
    return getattr(settings, "SCITEX_LIVE_PAPER_MAX_REPORT_BYTES", DEFAULT_MAX_REPORT_BYTES)


def _report(context, bundle) -> Mapping[str, Any] | None:
    snapshot = getattr(context, "evidence_report", None)
    if snapshot is not None:
        return snapshot
    try:
        return read_report(bundle.root, _limit())
    except ResourceError as error:
        if error.status != 404:
            log.warning("live-status: evidence report not read: %s", error)
        return None


def _live_report(bundle) -> Mapping[str, Any] | None:
    """The bundle's ``evidence-report.live.json``, read now; None when absent or unusable."""
    try:
        with ResourceReader(bundle.root) as reader:
            raw = reader.read(LIVE_REPORT, limit=_limit())
    except ResourceError as error:
        if error.status != 404:
            log.warning("live-status: live report not read: %s", error)
        return None
    try:
        report = json.loads(raw)
    except (UnicodeDecodeError, ValueError):
        log.warning("live-status: %s is not JSON", LIVE_REPORT)
        return None
    if not isinstance(report, Mapping) or not isinstance(report.get("claims"), list):
        log.warning("live-status: %s has no claims list", LIVE_REPORT)
        return None
    return report


def _since(request) -> float | None:
    """The moment hashes must be younger than: now for ``?full=1``, else ``?since=`` (a full check going on)."""
    if request.GET.get("full") == "1":
        # The files are read anew at most once per FULL_CHECK_SECONDS, whoever asks.
        return time.time() // FULL_CHECK_SECONDS * FULL_CHECK_SECONDS
    try:
        moment = float(request.GET.get("since") or 0)
    except ValueError:
        return None
    if not (moment > 0 and math.isfinite(moment)):
        return None
    return min(moment, time.time() // FULL_CHECK_SECONDS * FULL_CHECK_SECONDS)


def present_status(request, *, wait: float = 0.4, since: float | None = None) -> dict[str, Any]:
    """Every number's ONE present state (:mod:`...evidence._present`), for every view of this paper."""
    context = getattr(request, "live_paper_context", None)
    state = get_request_bundle_state(request)
    bundle = state.bundle
    if state.article is None:
        report = _report(context, bundle)
        live = _live_report(bundle)
    else:
        report = state.article.visible_report(state.article.report)
        live = state.article.visible_report(state.article.live_report)
    return check_claims(
        bundle,
        project_root=project_root() if state.article is not None else getattr(context, "resource_root", None),
        report=report,
        live=live,
        display_groups=read_claim_legend(bundle).get("display_groups"),
        since=since,
        wait=wait,
        max_file=getattr(settings, "SCITEX_LIVE_PAPER_MAX_CHECK_FILE_BYTES", MAX_FILE_BYTES),
        max_total=getattr(settings, "SCITEX_LIVE_PAPER_MAX_CHECK_TOTAL_BYTES", MAX_TOTAL_BYTES),
    )


def handle_live_status(request) -> Mapping[str, Any]:
    """Return :func:`~scitex_live_paper.evidence.live_check.check_claims` for this paper.

    Response: the ``scitex-live-paper.live-status/v1`` record plus the host's
    ``rebuild_url`` and ``live_url`` (each null when not given) and ``level``:
    the verification level asked for (``?level=1..4``), the highest one the
    host allows (``BundleContext.live_check_levels``) at most. This endpoint
    re-hashes (level 1) and reads the provider's live report (level 2 values);
    deeper levels are the provider's, asked for through ``live_url?level=``.

    Large files are read in the background: ``pending`` is true while some
    are, and the reader asks again. ``?full=1`` trusts no remembered hash;
    the answer's ``since`` goes into the questions that follow it.
    """
    context = getattr(request, "live_paper_context", None)
    allowed = normalize_levels(getattr(context, "live_check_levels", None))
    try:
        asked = int(request.GET.get("level") or 1)
    except ValueError:
        asked = 1
    level = max([lv for lv in allowed if lv <= asked] or [1])
    since = _since(request)
    status = present_status(request, since=since)
    # A full check is asked for once and then followed by its moment.
    status["since"] = since
    status["rebuild_url"] = getattr(context, "rebuild_url", None)
    status["live_url"] = getattr(context, "live_url", None)
    status["level"] = level
    status["levels"] = allowed
    return status
