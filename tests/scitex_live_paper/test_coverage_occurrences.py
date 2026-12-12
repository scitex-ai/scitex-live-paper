"""A claim printed in more than one place covers every place (no mocks).

The writer's anchors file points each claim's ``page``/``bbox`` at its first
appearance and lists the later ones under ``occurrences``; a value printed
in the text and again in a table may list only its second place there. Every
place is a registered claim to the coverage scan, through ``bundle.load()``
as every consumer reads it. A found table's box is the union of its cells.
"""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

import pymupdf
from scitex_live_paper.bundle import load
from scitex_live_paper.coverage import _table_box, scan_coverage


def _bbox(page, rect):
    return [round(v, 2) for v in rect * ~page.transformation_matrix]


def _bundle(root):
    """A value printed twice; its anchor names the first place, `occurrences` the second."""
    pdf = pymupdf.open()
    page = pdf.new_page(width=595, height=842)
    page.insert_text((72, 120), "The pruned graph kept 42.7 percent of the files.")
    page.insert_text((72, 300), "Files kept by the pruned graph: 42.7 percent.")
    first, second = (_bbox(page, rect) for rect in page.search_for("42.7"))
    data = pdf.tobytes()
    pdf.close()
    root.mkdir()
    (root / "manuscript.pdf").write_bytes(data)
    claim = {"claim_id": "kept", "file_path": "paper.tex", "claim_type": "value"}
    (root / "claims.json").write_text(json.dumps({"claims": [claim]}))
    anchors = {
        "kept": {
            "page": 1,
            "bbox": first,
            "occurrences": [{"page": 1, "bbox": second}],
        }
    }
    (root / "manuscript.pdf-anchors.json").write_text(
        json.dumps(
            {
                "schema": "scitex-writer.pdf-anchors/v1",
                "pdf_sha256": hashlib.sha256(data).hexdigest(),
                "anchors": anchors,
            }
        )
    )
    return root, data


def test_every_place_a_claim_is_printed_is_kept_and_covered(tmp_path):
    # Arrange
    root, data = _bundle(tmp_path / "bundle")

    # Act
    bundle = load(root)
    places = bundle.claims[0].extras["anchor"].get("occurrences")
    result = scan_coverage(data, bundle.claims)

    # Assert: the second place is kept, and neither place is reported.
    assert (len(places or ()), result["state"], result["findings"]) == (
        1,
        "complete",
        [],
    )


def test_a_tables_box_is_the_union_of_its_cells():
    # Arrange: PyMuPDF's box reaches right of the table and up over its caption.
    table = SimpleNamespace(
        bbox=(50.0, 80.0, 560.0, 300.0),
        cells=[(72.0, 110.0, 200.0, 130.0), None, (200.0, 130.0, 420.0, 290.0)],
    )

    # Act
    box = _table_box(table)

    # Assert
    assert box == (72.0, 110.0, 420.0, 290.0)
