"""Citation claims, read from the request's bundle (``claims.json`` ``citations``).

A citation is its own kind of claim: its source is the cited work. The claim
registry that wrote ``claims.json`` (schema 1.7 and later) lists them apart
from the data claims, each with ``claim_type: "citation"``, its state
(verified / suspect / failed), the formatted reference, the DOI and the
registry's resolution record (which fields of the entry match the resolved
record). The reader only shows them; it never resolves anything itself and
never imports the registry.

Only well-formed values pass: strings are bounded, links must be plain https
addresses, and anything unrecognised is dropped. A bundle without citations
(an older registry, or none cited) yields ``{"items": [], ...}`` and the
reader shows no Citations tab.
"""

from __future__ import annotations

import json

from ..._renderer._citations import CITATION_STATES, citation_claims
from .._evidence_files import ResourceError, ResourceReader

__all__ = ["CITATION_STATES", "read_citation_claims"]

_LIMIT = 8_388_608


def read_citation_claims(bundle) -> dict:
    """``{"items", "counts", "summary", "meanings"}`` from the bundle's claims.json.

    Read through the descriptor-rooted reader beneath the bundle; see
    :func:`scitex_live_paper._renderer._citations.citation_claims`.
    """
    try:
        with ResourceReader(bundle.root) as reader:
            raw = json.loads(reader.read("claims.json", limit=_LIMIT))
    except (ResourceError, OSError, ValueError):
        raw = None
    return citation_claims(raw)
