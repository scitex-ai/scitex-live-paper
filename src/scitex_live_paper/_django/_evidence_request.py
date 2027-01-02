"""Request-bound evidence snapshots and sibling resource URLs."""

from __future__ import annotations

import copy
import json
import os
import threading
from collections import OrderedDict
from collections.abc import Mapping
from pathlib import Path

try:
    from django.conf import settings
except ImportError as exc:
    raise ImportError("Mounted evidence requires scitex-live-paper[server]") from exc

import scitex_logging as slogging

from scitex_live_paper._renderer._compiled_paper import COMPILED_PAPER, COMPILED_SCHEMA
from scitex_live_paper._self_proof import SELF_PROOF_FILENAME, parse_self_proof
from scitex_live_paper.evidence import (
    ContractError,
    build_review_packet,
    validate_report,
)
from scitex_live_paper.evidence.citations import stream_sha256

from .._files._project_access import checks_project_files, may_read_file, project_root
from . import services
from ._evidence_files import (
    DEFAULT_MAX_REPORT_BYTES,
    ResourceError,
    ResourceReader,
    too_large,
)

log = slogging.getLogger(__name__)

#: A receipt is a few hundred bytes; anything near this is not one.
SELF_PROOF_MAX_BYTES = 1024 * 1024


def resource_url(request, endpoint: str, **parameters: str) -> str:
    """Retain host selectors on every page and owned asset request."""
    query = request.GET.copy()
    for key in ("claim_id", "name"):
        query.pop(key, None)
    for key, value in parameters.items():
        query[key] = value
    base = "/" + request.path.rsplit("/", 1)[0].lstrip("/")
    path = base.rstrip("/") + "/" + endpoint
    encoded = query.urlencode()
    return path + ("?" + encoded if encoded else "")


def read_self_proof(root):
    """The optional ``self-proof.json`` inside the authorized root, or ``None``.

    Read through the same descriptor-rooted reader as the report. A missing
    receipt is normal; an unreadable or malformed one is logged and ignored,
    never a reason to refuse the paper.
    """
    try:
        with ResourceReader(root) as reader:
            raw = reader.read(SELF_PROOF_FILENAME, limit=SELF_PROOF_MAX_BYTES)
    except ResourceError as error:
        if error.status != 404:
            log.warning("ignoring %s: %s", SELF_PROOF_FILENAME, error)
        return None
    return parse_self_proof(raw)


#: Parsed reports kept per worker, keyed by the file's identity, so the viewer's
#: requests for one paper (page, claims, graphs) parse its report once.
_REPORT_CACHE_BYTES = 128 * 1024 * 1024
_REPORTS: OrderedDict = OrderedDict()
_REPORTS_LOCK = threading.Lock()


def read_report(root, limit):
    """The bundle's parsed ``evidence-report.json`` (never mutate it).

    Read through the descriptor-rooted reader. The parse is cached under the
    opened file's device, inode, size and modification time, so a rewritten
    report is read again; reports over *limit* bytes are refused (413).
    """
    return _read_report(root, limit)[1]


def _read_report(root, limit, name="evidence-report.json"):
    """``(identity, snapshot)`` of the bundle's report: see :func:`read_report`."""
    with ResourceReader(root) as reader:
        with reader.open_regular_file(name) as stream:
            info = os.fstat(stream.fileno())
            if info.st_size > limit:
                raise too_large(
                    "Paper resource exceeds its size limit",
                    limit=limit,
                    size=info.st_size,
                )
            key = (str(root), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
            with _REPORTS_LOCK:
                if key in _REPORTS:
                    _REPORTS.move_to_end(key)
                    return key, _REPORTS[key]
            raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise too_large("Paper resource exceeds its size limit", limit=limit, size=None)
    try:
        snapshot = json.loads(raw)
    except (UnicodeDecodeError, ValueError):
        raise ResourceError("Invalid evidence report JSON", 400) from None
    with _REPORTS_LOCK:
        _REPORTS[key] = snapshot
        while (
            sum(entry[3] for entry in _REPORTS) > _REPORT_CACHE_BYTES
            and len(_REPORTS) > 1
        ):
            _REPORTS.popitem(last=False)
            _PACKETS.clear()  # packets refer to reports by identity
    return key, snapshot


#: Review packets built from a cached report, per worker: building one copies,
#: validates and indexes every claim (seconds for a 900-claim report), and the
#: reader asks for it on every claim it opens. Keyed by the report's identity,
#: the self-proof receipt and the page's graph links, so any change rebuilds.
_PACKETS: OrderedDict = OrderedDict()
_MAX_PACKETS = 8


def article_report(bundle, snapshot=None, *, name="evidence-report.json"):
    """Load the prepared report only while its file is authorized."""
    if not may_read_file(bundle.root / name):
        return None
    if snapshot is not None:
        return snapshot
    limit = getattr(settings, "SCITEX_LIVE_PAPER_MAX_REPORT_BYTES", DEFAULT_MAX_REPORT_BYTES)
    try:
        return _read_report(bundle.root, limit, name)[1]
    except ResourceError as error:
        if error.status != 404:
            log.warning("article evidence report not loaded: %s", error)
        return None


def article_content(bundle, snapshot=None):
    """Build the same hosted projection for the reader, REST and MCP."""
    from ._article_content import ArticleContent

    return ArticleContent(
        bundle,
        article_report(bundle, snapshot),
        article_report(bundle, name="evidence-report.live.json"),
    )


def request_evidence(request):
    """Copy a host snapshot or read the canonical report inside its bundle.

    The report's project_root is metadata, never a filesystem capability.
    No provider is invoked and the host's snapshot is never modified. A
    packet built from the bundle's own report file is reused until the file
    changes: callers read it and never modify it.
    """
    context = getattr(request, "live_paper_context", None)
    if checks_project_files():
        state = services.get_request_bundle_state(request)
        article = state.article
        if article.report is None:
            raise ResourceError("Paper evidence report not found", 404)
        root = project_root()
        snapshot = article.visible_report(article.report)
        if snapshot is None:
            raise ResourceError("Invalid evidence report contract", 400)
        proof = read_self_proof(root) if article.complete else None
        return root, _build_packet(request, snapshot, proof)
    root = getattr(context, "resource_root", None)
    snapshot = getattr(context, "evidence_report", None)
    bundle = None
    if root is None or snapshot is None:
        bundle = services.get_request_bundle_state(request).bundle
    root = root if root is not None else bundle.root
    self_proof = read_self_proof(root)
    if snapshot is not None:
        return root, _build_packet(request, snapshot, self_proof)
    limit = getattr(
        settings, "SCITEX_LIVE_PAPER_MAX_REPORT_BYTES", DEFAULT_MAX_REPORT_BYTES
    )
    identity, snapshot = _read_report(bundle.root, limit)
    key = (identity, repr(self_proof), resource_url(request, "graph.html"))
    with _REPORTS_LOCK:
        if key in _PACKETS:
            _PACKETS.move_to_end(key)
            return root, _PACKETS[key]
    packet = _build_packet(request, snapshot, self_proof)
    with _REPORTS_LOCK:
        for stale in [
            k for k in _PACKETS if k[0][0] == identity[0] and k[0] != identity
        ]:
            del _PACKETS[stale]  # this bundle's report was rewritten
        _PACKETS[key] = packet
        while len(_PACKETS) > _MAX_PACKETS:
            _PACKETS.popitem(last=False)
    return root, packet


def _build_packet(request, snapshot, self_proof):
    """Validate a copy of *snapshot* and build its review packet (400 if invalid)."""
    report = copy.deepcopy(snapshot)
    try:
        validate_report(report)
        for claim in report["claims"]:
            if not isinstance(claim["claim_id"], str) or not claim["claim_id"]:
                raise ValueError
            name = claim["location"].get("file")
            if name is not None and not isinstance(name, str):
                raise ValueError
            text = claim.get("stated_text")
            if text is not None and not isinstance(text, str):
                raise ValueError
            source = claim.get("source")
            if source is not None and not isinstance(source, Mapping):
                raise ValueError
        report["project_root"] = "."
        urls = {
            claim["claim_id"]: resource_url(
                request, "graph.html", claim_id=claim["claim_id"]
            )
            for claim in report["claims"]
        }
        packet = build_review_packet(report, urls, self_proof=self_proof)
    except (ContractError, KeyError, TypeError, ValueError):
        raise ResourceError("Invalid evidence report contract", 400) from None
    return packet


def _claim_files(request):
    """``(root, files)``: the manuscript file of every claim, without the report.

    From the host's report snapshot when it gave one; else from the bundle's
    claim list, once the bundle's report is known to exist (404 otherwise).
    """
    context = getattr(request, "live_paper_context", None)
    root = getattr(context, "resource_root", None)
    snapshot = getattr(context, "evidence_report", None)
    if checks_project_files():
        state = services.get_request_bundle_state(request)
        if state.article.report is None or not state.article.complete:
            raise ResourceError("Paper evidence report not found", 404)
        return project_root(), [claim.file_path for claim in state.bundle.claims]
    if snapshot is not None:
        claims = snapshot.get("claims") if isinstance(snapshot, Mapping) else None
        files = [
            claim["location"].get("file")
            for claim in claims or ()
            if isinstance(claim, Mapping) and isinstance(claim.get("location"), Mapping)
        ]
        return root, [name for name in files if isinstance(name, str)]
    bundle = services.get_request_bundle_state(request).bundle
    with ResourceReader(bundle.root) as reader:
        reader.check_regular_file("evidence-report.json")
    root = root if root is not None else bundle.root
    return root, [claim.file_path for claim in bundle.claims]


def read_compiled_manuscript(reader, limit):
    """Return the HTML reported for this PDF, if the project publishes it."""
    try:
        encoded = reader.read(COMPILED_PAPER, limit=limit)
    except ResourceError as error:
        if error.status == 404:
            return None
        raise
    try:
        artifact = json.loads(encoded.decode("utf-8"))
        if (
            not isinstance(artifact, dict)
            or artifact.get("schema") != COMPILED_SCHEMA
            or not isinstance(artifact.get("html"), str)
            or not artifact["html"].strip()
        ):
            raise ValueError
    except (UnicodeError, ValueError, RecursionError):
        raise ResourceError("Compiled manuscript HTML is invalid", 400) from None
    with reader.open_regular_file("manuscript.pdf") as pdf:
        if stream_sha256(pdf) != artifact.get("pdf_sha256"):
            raise ResourceError("Rebuild the HTML for this manuscript PDF.", 409)
    return artifact["html"]


def manuscript_url(request, *, inline=False):
    """Offer the HTML reader when the paper's claims sit in manuscript text.

    The reader page asks this on every load, so it never parses the evidence
    report (tens of megabytes for a large paper): it checks that the report
    exists and reads the claims' files from the bundle's own claim list (or
    the host's report snapshot), which name the same manuscript files. The
    report itself is read when a claim's evidence or the HTML is opened.
    """
    from scitex_live_paper.bundle import (
        BundleMissingError,
        BundleOutsideProjectError,
    )

    context = getattr(request, "live_paper_context", None)
    if getattr(request, "live_paper_empty_reason", None):
        return None
    if context is None:
        try:
            services.resolve_bundle_path()
        except RuntimeError:  # An unconfigured shell has no bundle to advertise.
            return None
    parameters = {"inline": "1"} if inline else {}
    try:
        root, files = _claim_files(request)
    except (BundleMissingError, BundleOutsideProjectError):
        return None
    except ResourceError as error:
        if error.status == 404:
            return None
        # A present but inaccessible report still has an actionable route;
        # opening it surfaces the precise refusal instead of hiding it.
        return resource_url(request, "paper.html", **parameters)
    if not any(name and Path(name).suffix.lower() != ".pdf" for name in files):
        try:
            with ResourceReader(root) as reader:
                reader.check_regular_file(COMPILED_PAPER)
        except ResourceError as error:
            if error.status == 404:
                return None
    return resource_url(request, "paper.html", **parameters)
