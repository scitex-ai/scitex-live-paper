"""``api/claim-supports``: what each sentence claim rests on, for the reader's spines.

``{"supports": {claim_id: [{"id", "kind", "state"}]}}`` for every claim whose
evidence graph names claims, citations or files it rests on (contract 1.6.0,
:mod:`scitex_live_paper.evidence._supports`). Read from the review packet, so
the report is parsed, validated and cached once for every reader request; a
paper without a report rests on nothing and gets an empty map.
"""

try:
    from django.http import JsonResponse
except ImportError as exc:
    raise ImportError(
        "The Live Paper supports endpoint requires scitex-live-paper[django]"
    ) from exc

from ...evidence._supports import claim_supports
from .._evidence_files import ResourceError
from .._evidence_request import request_evidence


def handle_claim_supports(request):
    try:
        _root, packet = request_evidence(request)
    except ResourceError as error:
        if error.status != 404:
            raise
        return JsonResponse(
            {"supports": {}}, headers={"Cache-Control": "private, no-store"}
        )
    # The packet lists every claim once, under what the reader should look at
    # first (needs_inspection) or what holds (supported); each keeps its graph.
    claims = [*(packet.get("needs_inspection") or []), *(packet.get("supported") or [])]
    return JsonResponse(
        {"supports": claim_supports(claims)},
        headers={"Cache-Control": "private, no-store"},
    )
