"""Coverage scan for the viewer's currently authorized manuscript.

The scan reads every page of the PDF (seconds for a long manuscript), and the
reader asks for it on every load. Its result is kept in the host's Django
cache under :func:`~scitex_live_paper.coverage.coverage_key`, a digest of
everything the scan reads, so a repeat load is a cache read and any change to
the PDF, the claims, their anchors, the citations, the legend or the scan
itself is scanned again.

A bundle with a supplement (``supplementary.pdf``) is scanned per PDF, each
against the claims' places in that PDF, and every finding names its
``document`` (``manuscript`` or ``supplementary``).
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

#: Each bundle PDF's file name in the bundle.
_DOCUMENT_FILES = {"manuscript": "manuscript.pdf", "supplementary": "supplementary.pdf"}


def coverage_inputs(bundle, document="manuscript"):
    """``(pdf, claims, citations, legend, noclaim, document)``: what the scan reads."""
    try:
        with ResourceReader(bundle.root) as reader:
            pdf = reader.read(_DOCUMENT_FILES[document], limit=MAX_PDF_BYTES)
    except (ResourceError, OSError):
        pdf = b""
    citations = read_citation_claims(bundle)["items"] if pdf else ()
    legend = read_claim_legend(bundle) if pdf else None
    if document == "manuscript":
        noclaim = getattr(bundle, "pdf_noclaim", ()) if pdf else ()
    else:
        noclaim = getattr(bundle, "supplementary_noclaim", ()) if pdf else ()
    return pdf, bundle.claims, citations, legend, noclaim, document


def cache_key(inputs):
    """The cache entry for a scan of *inputs*, or None when there is no PDF."""
    return _CACHE_PREFIX + coverage_key(*inputs) if inputs[0] else None


def _document_scan(bundle, document):
    inputs = coverage_inputs(bundle, document)
    key = cache_key(inputs)
    result = cache.get(key) if key else None
    if result is None:
        result = scan_coverage(*inputs)
        if key and result.get("state") != "unavailable":
            cache.set(key, result, CACHE_SECONDS)
    return result


def _merged(results):
    """One response over the per-document scans, each finding labelled."""
    states = [result.get("state") for result in results.values()]
    if all(state == "unavailable" for state in states):
        return {"state": "unavailable", "findings": []}
    findings = [
        {**finding, "document": document}
        for document, result in results.items()
        for finding in result.get("findings", [])
    ]
    complete = all(state == "complete" for state in states)
    return {
        "state": "complete" if complete else "partial",
        "pages_checked": sum(r.get("pages_checked", 0) for r in results.values()),
        "documents": {
            document: {
                "state": result.get("state"),
                "pages_checked": result.get("pages_checked", 0),
            }
            for document, result in results.items()
        },
        "findings": findings,
    }


def handle_claim_coverage(request):
    state = get_request_bundle_state(request)
    bundle = state.bundle
    if state.article is not None and not state.article.complete:
        return JsonResponse({"state": "unavailable", "findings": []})
    result = _document_scan(bundle, "manuscript")
    if getattr(bundle, "supplementary_path", None) is not None:
        result = _merged(
            {
                "manuscript": result,
                "supplementary": _document_scan(bundle, "supplementary"),
            }
        )
    return JsonResponse(result, headers={"Cache-Control": "private, no-store"})
