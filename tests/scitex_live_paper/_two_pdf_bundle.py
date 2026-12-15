"""A synthetic bundle with a manuscript and a supplement (no paper data).

Both PDFs are drawn here with PyMuPDF: each page prints one number per claim
placed on it, and the anchors files record where, exactly as scitex-writer
writes ``<pdf>-anchors.json`` (``pdf_sha256`` of the PDF bytes, ``anchors``
keyed by claim id). Citation verdicts come per PDF
(``<pdf>-citation-verification.json``); one key is cited in both.

Claims:

- ``main_only``: printed in the manuscript (page 1);
- ``both``: printed in the manuscript (page 2) and in the supplement (page 1);
- ``supp_only``: printed only in the supplement (page 2);
- ``unplaced``: printed nowhere.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

#: Where each claim is printed: {document: {claim_id: (page, text)}}.
PLACES = {
    "manuscript": {"main_only": (1, "41.5"), "both": (2, "17")},
    "supplementary": {"both": (1, "17"), "supp_only": (2, "0.83")},
}
#: Citation keys each PDF cites (``k2`` in both).
CITED = {"manuscript": ("k1", "k2"), "supplementary": ("k2", "k3")}
CLAIM_IDS = ("main_only", "both", "supp_only", "unplaced")


def _draw(path: Path, title: str, pages: int, places: dict) -> dict:
    """Write a *pages*-page PDF; return ``{claim_id: anchor}`` of its numbers."""
    import pymupdf

    doc = pymupdf.open()
    anchors = {}
    for number in range(1, pages + 1):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 80), f"{title}, page {number}", fontsize=14)
        for claim_id, (on_page, text) in places.items():
            if on_page != number:
                continue
            y = 200 + 40 * len([a for a in anchors.values() if a["page"] == number])
            page.insert_text(
                (72, y), f"The measured value is {text} units.", fontsize=11
            )
            hits = page.search_for(text)
            box = hits[-1]
            height = page.rect.height
            anchors[claim_id] = {
                "page": number,
                "bbox": [
                    round(box.x0, 2),
                    round(height - box.y1, 2),
                    round(box.x1, 2),
                    round(height - box.y0, 2),
                ],
            }
    doc.save(path)
    doc.close()
    return anchors


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_two_pdf_bundle(root: Path, *, supplement: bool = True) -> Path:
    """Write the bundle into *root* (created); returns *root*."""
    root.mkdir(parents=True, exist_ok=True)
    documents = {"manuscript": ("Main text", 3)}
    if supplement:
        documents["supplementary"] = ("Supplementary material", 3)
    for document, (title, pages) in documents.items():
        pdf = root / f"{document}.pdf"
        anchors = _draw(pdf, title, pages, PLACES[document])
        (root / f"{pdf.name}-anchors.json").write_text(
            json.dumps(
                {
                    "schema": "scitex-writer.pdf-anchors/v1",
                    "pdf": pdf.name,
                    "pdf_sha256": _sha(pdf),
                    "anchors": anchors,
                }
            )
        )
        (root / f"{pdf.name}-citation-verification.json").write_text(
            json.dumps(
                {
                    "schema": "scitex-live-paper/citation-verification/v1",
                    "pdf": pdf.name,
                    "pdf_sha256": _sha(pdf),
                    "citations": {
                        key: {"status": "verified"} for key in CITED[document]
                    },
                }
            )
        )
    claims = [
        {
            "claim_id": claim_id,
            "file_path": "paper.tex",
            "line_number": index + 1,
            "claim_type": "value",
            "claim_value": claim_id.replace("_", " "),
            "status": "verified",
        }
        for index, claim_id in enumerate(CLAIM_IDS)
    ]
    keys = sorted({key for document in documents for key in CITED[document]})
    citations = [
        {
            "claim_id": key,
            "claim_type": "citation",
            "cite_key": key,
            "status": "verified",
            "reference": f"Author {key} (2020). A cited work.",
        }
        for key in keys
    ]
    (root / "claims.json").write_text(
        json.dumps(
            {
                "schema_version": "1.7",
                "claims": claims,
                "citations": citations,
            }
        )
    )
    return root
