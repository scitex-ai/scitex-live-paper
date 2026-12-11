"""Text the author marks as not a claim is never reported by the coverage scan.

Some numbers are not results and no rule can tell them apart from one: a
level name ("levels 0, 1 or 2"), a postcode in an affiliation, a statistic
quoted from the literature. scitex-writer's ``\\noclaim{...}`` records where
such text is printed as the anchors file's ``noclaim`` regions; the scan skips
anything inside them and still reports the hand-typed result beside them.

The fixture is a one-page manuscript bundle built with PyMuPDF: the PDF, a
``claims.json`` and the writer's ``manuscript.pdf-anchors.json`` with the
regions, read back through ``bundle.load()`` as every consumer reads it.
"""

from __future__ import annotations

import hashlib
import json

import pymupdf
import pytest
from scitex_live_paper._pdf_anchors import pdf_anchor_issues
from scitex_live_paper.bundle import load
from scitex_live_paper.coverage import scan_coverage

LINES = [
    "1. Methods",
    "The pruned graph keeps levels 0, 1 or 2 of the full dependency structure.",
    "Earlier work reported 73% agreement between two raters on similar data.",
    "Institute of Testing, Example Road, Postcode 3010, Some Country, Earth.",
    "We measured an accuracy of 87.5 on the held-out set across all subjects.",
    "The remaining text explains the method in plain words without any values.",
]

#: The text each test marks as not a claim, as the author would wrap it.
MARKED = ["0, 1 or 2", "73%"]
#: The affiliation line is marked as a whole block, as the writer marks it.
BLOCK_LINE = 3


def _pdf_bbox(page, rect):
    """A PyMuPDF rect (top-left origin) in PDF points from the bottom-left corner."""
    return [round(v, 2) for v in rect * ~page.transformation_matrix]


@pytest.fixture
def manuscript():
    """``(pdf bytes, noclaim regions)`` of the one-page manuscript."""
    pdf = pymupdf.open()
    page = pdf.new_page(width=595, height=842)
    for index, text in enumerate(LINES):
        font = "hebo" if index == 0 else "helv"
        page.insert_text((72, 120 + 22 * index), text, fontname=font, fontsize=10)
    regions = []
    for text in MARKED:
        (rect,) = page.search_for(text)
        regions.append({"page": 1, "bbox": _pdf_bbox(page, rect)})
    line = page.search_for(LINES[BLOCK_LINE])[0]
    block = pymupdf.Rect(page.rect.x0 + 60, line.y0 - 4, page.rect.x1 - 60, line.y1 + 4)
    regions.append({"page": 1, "bbox": _pdf_bbox(page, block)})
    yield pdf.tobytes(), regions
    pdf.close()


@pytest.fixture
def bundle_dir(tmp_path, manuscript):
    """A bundle whose writer sidecar carries the ``noclaim`` regions."""
    data, regions = manuscript
    root = tmp_path / "bundle"
    root.mkdir()
    (root / "manuscript.pdf").write_bytes(data)
    (root / "claims.json").write_text(json.dumps({"claims": []}), encoding="utf-8")
    (root / "manuscript.pdf-anchors.json").write_text(
        json.dumps(
            {
                "schema": "scitex-writer.pdf-anchors/v1",
                "pdf_sha256": hashlib.sha256(data).hexdigest(),
                "anchors": {},
                "noclaim": regions,
            }
        ),
        encoding="utf-8",
    )
    return root


def _labels(result):
    return sorted(item["label"] for item in result["findings"])


def test_without_marks_every_number_is_reported(manuscript):
    # Arrange
    data, _regions = manuscript

    # Act
    result = scan_coverage(data, [])

    # Assert
    assert _labels(result) == sorted(["0", "1", "2", "73%", "3010", "87.5"])


def test_marked_text_is_skipped_and_the_result_is_still_reported(manuscript):
    # Arrange
    data, regions = manuscript

    # Act
    result = scan_coverage(data, [], noclaim=regions)

    # Assert
    assert (result["state"], _labels(result)) == ("complete", ["87.5"])


def test_a_region_on_another_page_marks_nothing_here(manuscript):
    # Arrange
    data, regions = manuscript
    elsewhere = [{**region, "page": 2} for region in regions]

    # Act
    result = scan_coverage(data, [], noclaim=elsewhere)

    # Assert
    assert _labels(result) == sorted(["0", "1", "2", "73%", "3010", "87.5"])


def test_invalid_regions_are_ignored(manuscript):
    # Arrange
    data, _regions = manuscript
    broken = [{"page": 0, "bbox": [0, 0, 600, 900]}, {"page": 1, "bbox": "all"}]

    # Act
    result = scan_coverage(data, [], noclaim=broken)

    # Assert
    assert "87.5" in _labels(result) and "3010" in _labels(result)


def test_bundle_load_reads_the_regions_from_the_writer_sidecar(bundle_dir, manuscript):
    # Arrange
    _data, regions = manuscript

    # Act
    bundle = load(bundle_dir)

    # Assert
    assert bundle.pdf_noclaim == regions


def test_coverage_through_a_loaded_bundle_reports_only_the_result(bundle_dir):
    # Arrange
    bundle = load(bundle_dir)
    data = (bundle_dir / "manuscript.pdf").read_bytes()

    # Act
    result = scan_coverage(data, bundle.claims, noclaim=bundle.pdf_noclaim)

    # Assert
    assert _labels(result) == ["87.5"]


def test_a_stale_sidecar_gives_no_regions(bundle_dir):
    # Arrange
    sidecar = bundle_dir / "manuscript.pdf-anchors.json"
    payload = json.loads(sidecar.read_text())
    payload["pdf_sha256"] = "0" * 64
    sidecar.write_text(json.dumps(payload))

    # Act
    bundle = load(bundle_dir)

    # Assert
    assert bundle.pdf_noclaim == []


def test_contract_check_names_a_malformed_region(bundle_dir):
    # Arrange
    sidecar = bundle_dir / "manuscript.pdf-anchors.json"
    payload = json.loads(sidecar.read_text())
    payload["noclaim"].append({"page": 1, "bbox": [5, 5, 1, 1]})
    sidecar.write_text(json.dumps(payload))

    # Act
    issues = pdf_anchor_issues(bundle_dir, bundle_dir / "manuscript.pdf")

    # Assert
    assert issues == [
        "manuscript.pdf-anchors.json: noclaim[3] needs page >= 1 and bbox [x0, y0, x1, y1]"
    ]
