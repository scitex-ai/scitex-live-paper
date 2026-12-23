"""Where a bundle's claims are printed: its PDFs and their anchors files.

Split out of :mod:`scitex_live_paper.bundle` (which re-exports the public
names). A bundle carries ``manuscript.pdf`` and, optionally, the supplement
``supplementary.pdf``; each PDF's anchors file places claims in it (see
:mod:`scitex_live_paper._pdf_anchors`). The manuscript's places are a claim's
``extras["anchor"]``, the supplement's its ``extras["supplementary_anchor"]``.
The Mermaid DAG's navigation links reach claims marked in either PDF.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ._files._members import LOCAL_FILES, MemberFiles
from ._pdf_anchors import _read_sidecar, _valid_anchor, read_pdf_sidecar

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from .bundle import Claim

__all__ = ["DOCUMENT_TYPES", "SUPPLEMENTARY_ANCHOR", "SUPPLEMENTARY_FILENAME"]

#: The supplement's file name in a bundle (scitex-writer's name).
SUPPLEMENTARY_FILENAME = "supplementary.pdf"

#: The documents a bundle can carry, in reading order (``api/pdf?doc_type=``).
DOCUMENT_TYPES = ("manuscript", "supplementary")

#: ``Claim.extras`` key of a claim's place in the supplement. A claim printed
#: in the manuscript keeps it in ``extras["anchor"]``; one printed in the
#: supplement (only, or as well) has it here, so every reader that knows only
#: ``anchor`` keeps marking the manuscript alone.
SUPPLEMENTARY_ANCHOR = "supplementary_anchor"


_DAG_NODE_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,127}")
_DAG_NODE_KINDS = frozenset({"source", "input", "processing", "output", "claim"})


def _apply_pdf_anchors(
    root: Path, manuscript_path: Path, claims: list[Claim]
) -> tuple[Path | None, dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Anchor claims from the bundle's PDF anchors sidecar.

    The sidecar is read by :func:`scitex_live_paper._pdf_anchors.read_pdf_anchors`
    (filename precedence, size cap, link refusal, PDF hash and box checks
    are documented there). Its anchors were measured on the exact PDF bytes,
    so an anchor from it replaces any inline ``claim.anchor`` for that claim;
    claims it does not cover keep their inline anchor. Returns the sidecar
    path (``None`` when none was usable), the applied anchors and the
    sidecar's not-a-claim regions.
    """
    sidecar, anchors, noclaim = read_pdf_sidecar(root, manuscript_path)
    for claim in claims:
        if claim.claim_id in anchors:
            claim.extras["anchor"] = dict(anchors[claim.claim_id])
    return sidecar, anchors, noclaim


def _resolve_supplementary(
    root: Path, files: MemberFiles = LOCAL_FILES
) -> Path | None:
    """``supplementary.pdf`` when it is a regular file inside *root*, else ``None``."""
    path = root / SUPPLEMENTARY_FILENAME
    try:
        if path.is_symlink() or not path.is_file():
            return None
        if not path.resolve().is_relative_to(root.resolve()):
            return None
    except OSError:
        return None
    return path if files.has(path) else None


def _apply_supplementary_anchors(
    root: Path, supplementary: Path | None, claims: list[Claim]
) -> tuple[Path | None, dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Place claims in the supplement from ``supplementary.pdf-anchors.json``.

    Read by the same reader as the manuscript's sidecar, without the legacy
    ``pdf-anchors.json`` (that name is the manuscript's). Each placement goes
    to ``claim.extras["supplementary_anchor"]``; ``extras["anchor"]`` stays
    the manuscript's.
    """
    if supplementary is None:
        return None, {}, []
    sidecar, anchors, noclaim = read_pdf_sidecar(root, supplementary, legacy=False)
    for claim in claims:
        if claim.claim_id in anchors:
            claim.extras[SUPPLEMENTARY_ANCHOR] = dict(anchors[claim.claim_id])
    return sidecar, anchors, noclaim


def _anchored_claim_ids(claims: list[Claim], manuscript: Path) -> set[str]:
    """Claims with a mark in a bundle PDF: the manuscript's, or the supplement's."""
    keys = (
        ("anchor", SUPPLEMENTARY_ANCHOR)
        if manuscript.suffix.lower() == ".pdf"
        else (SUPPLEMENTARY_ANCHOR,)
    )
    return {
        claim.claim_id
        for claim in claims
        if any(_valid_anchor(claim.extras.get(key)) for key in keys)
    }


def _load_dag_navigation(
    path: Path, anchored_ids: set[str]
) -> dict[str, dict[str, str]]:
    """Read node kinds and retain links only to claims with usable PDF anchors."""
    data = _read_sidecar(path)
    if not isinstance(data, dict):
        return {}
    navigation = {}
    for node_id, record in data.items():
        if not _DAG_NODE_ID.fullmatch(node_id) or not isinstance(record, dict):
            continue
        kind = record.get("kind")
        if not isinstance(kind, str) or kind not in _DAG_NODE_KINDS:
            continue
        node = {"kind": kind}
        claim_id = record.get("claim_id")
        if isinstance(claim_id, str) and claim_id in anchored_ids:
            node["claim_id"] = claim_id
        navigation[node_id] = node
    return navigation
