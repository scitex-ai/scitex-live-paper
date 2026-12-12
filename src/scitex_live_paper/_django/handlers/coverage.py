"""Coverage scan for the viewer's currently authorized manuscript.

The scan reads every page of the PDF (seconds for a long manuscript), and the
reader asks for it on every load. Its result is kept in the host's Django
cache under :func:`~scitex_live_paper.coverage.coverage_key`, a digest of
everything the scan reads, so a repeat load is a cache read and any change to
the PDF, the claims, their anchors, the citations, the legend or the scan
itself is scanned again.
"""

try:
    from django.core.cache import cache
    from django.http import JsonResponse
except ImportError as exc:
    raise ImportError(
        "The Live Paper coverage endpoint requires scitex-live-paper[django]"
    ) from exc

from ...coverage import MAX_PDF_BYTES, coverage_key, scan_coverage
from .._evidence_files import ResourceError, ResourceReader
from ..services import get_request_bundle_state
from ._citation_claims import read_citation_claims
from ._claim_legend import read_claim_legend

#: How long a scan result is kept: the key changes with any input, so this
#: only bounds how long an unused result occupies the cache.
CACHE_SECONDS = 7 * 24 * 3_600
_CACHE_PREFIX = "scitex-live-paper:coverage:"


def coverage_inputs(bundle):
    """``(pdf, claims, citations, legend, noclaim)``: what the scan reads."""
    try:
        with ResourceReader(bundle.root) as reader:
            pdf = reader.read("manuscript.pdf", limit=MAX_PDF_BYTES)
    except (ResourceError, OSError):
        pdf = b""
    citations = read_citation_claims(bundle)["items"] if pdf else ()
    legend = read_claim_legend(bundle) if pdf else None
    noclaim = getattr(bundle, "pdf_noclaim", ()) if pdf else ()
    return pdf, bundle.claims, citations, legend, noclaim


def cache_key(inputs):
    """The cache entry for a scan of *inputs*, or None when there is no PDF."""
    return _CACHE_PREFIX + coverage_key(*inputs) if inputs[0] else None


def handle_claim_coverage(request):
    inputs = coverage_inputs(get_request_bundle_state(request).bundle)
    key = cache_key(inputs)
    result = cache.get(key) if key else None
    if result is None:
        result = scan_coverage(*inputs)
        if key and result.get("state") != "unavailable":
            cache.set(key, result, CACHE_SECONDS)
    return JsonResponse(result, headers={"Cache-Control": "private, no-store"})
