"""Request-bound evidence snapshots and sibling resource URLs."""

from __future__ import annotations

import copy
import json
import os
import threading
from collections import OrderedDict
from collections.abc import Mapping

try:
    from django.conf import settings
except ImportError as exc:
    raise ImportError("Mounted evidence requires scitex-live-paper[server]") from exc

import scitex_logging as slogging

from scitex_live_paper._renderer._compiled_paper import COMPILED_PAPER, COMPILED_SCHEMA
from scitex_live_paper._renderer.paper import manuscript_text_entries
from scitex_live_paper._self_proof import SELF_PROOF_FILENAME, parse_self_proof
from scitex_live_paper.evidence import (
    ContractError,
    build_review_packet,
    validate_report,
)
from scitex_live_paper.evidence.citations import stream_sha256

from . import services
from ._evidence_files import DEFAULT_MAX_REPORT_BYTES, ResourceError, ResourceReader, too_large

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
    with ResourceReader(root) as reader:
        with reader.open_regular_file("evidence-report.json") as stream:
            info = os.fstat(stream.fileno())
            if info.st_size > limit:
                raise too_large(
                    "Paper resource exceeds its size limit", limit=limit, size=info.st_size
                )
            key = (str(root), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
            with _REPORTS_LOCK:
                if key in _REPORTS:
                    _REPORTS.move_to_end(key)
                    return _REPORTS[key]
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
    return snapshot


def request_evidence(request):
    """Copy a host snapshot or read the canonical report inside its bundle.

    The report's project_root is metadata, never a filesystem capability.
    No provider is invoked and the host's snapshot is never modified.
    """
    context = getattr(request, "live_paper_context", None)
    root = getattr(context, "resource_root", None)
    snapshot = getattr(context, "evidence_report", None)
    bundle = None
    if root is None or snapshot is None:
        bundle = services.get_request_bundle_state(request).bundle
    root = root if root is not None else bundle.root
    if snapshot is None:
        limit = getattr(
            settings, "SCITEX_LIVE_PAPER_MAX_REPORT_BYTES", DEFAULT_MAX_REPORT_BYTES
        )
        snapshot = read_report(bundle.root, limit)
    report = copy.deepcopy(snapshot)
    self_proof = read_self_proof(root)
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
    return root, packet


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
    """Offer the HTML reader when the authorized report names manuscript text."""
    from scitex_live_paper.bundle import BundleMissingError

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
        root, review = request_evidence(request)
    except BundleMissingError:
        return None
    except ResourceError as error:
        if error.status == 404:
            return None
        # A present, invalid or inaccessible report still has an actionable
        # route; opening it surfaces the precise refusal instead of hiding it.
        return resource_url(request, "paper.html", **parameters)
    if not manuscript_text_entries(review):
        try:
            with ResourceReader(root) as reader:
                reader.check_regular_file(COMPILED_PAPER)
        except ResourceError as error:
            if error.status == 404:
                return None
    return resource_url(request, "paper.html", **parameters)
