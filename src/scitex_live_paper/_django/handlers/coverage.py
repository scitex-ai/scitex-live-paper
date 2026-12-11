"""Coverage scan for the viewer's currently authorized manuscript."""

try:
    from django.http import JsonResponse
except ImportError as exc:
    raise ImportError(
        "The Live Paper coverage endpoint requires scitex-live-paper[django]"
    ) from exc

from ...coverage import MAX_PDF_BYTES, scan_coverage
from .._evidence_files import ResourceError, ResourceReader
from ..services import get_request_bundle_state
from ._citation_claims import read_citation_claims
from ._claim_legend import read_claim_legend


def handle_claim_coverage(request):
    bundle = get_request_bundle_state(request).bundle
    try:
        with ResourceReader(bundle.root) as reader:
            pdf = reader.read("manuscript.pdf", limit=MAX_PDF_BYTES)
    except (ResourceError, OSError):
        pdf = b""
    citations = read_citation_claims(bundle)["items"] if pdf else ()
    legend = read_claim_legend(bundle) if pdf else None
    noclaim = getattr(bundle, "pdf_noclaim", ()) if pdf else ()
    result = scan_coverage(pdf, bundle.claims, citations, legend, noclaim)
    return JsonResponse(result, headers={"Cache-Control": "private, no-store"})
