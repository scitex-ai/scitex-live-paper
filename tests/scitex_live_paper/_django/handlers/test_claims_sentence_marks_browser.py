"""What the marks on the paper promise, in Chromium (no mocks).

A number compared with its source is green. A sentence resting on verified
evidence is grey, on the page and in the PDF downloaded with highlights: what
it concludes was not checked. The header names the commit a bundle records.
"""

from __future__ import annotations

import json
import os

import pymupdf
import pytest

from scitex_live_paper._django.views import _paper_version

from .test_evidence_pages import evidence_host, with_files  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot
from .test_pdf_supplementary_browser import _two_pdf_paper, _wait_for_document

GREEN, GREY = "#2da44e", "#6e7781"
COMMIT = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"

#: The mark colour of each claim on the first page.
COLOURS = """() => Object.fromEntries([...document.querySelectorAll('.lp-rich-overlay')]
  .map((mark) => [mark.dataset.overlayId,
    getComputedStyle(mark).getPropertyValue('--lp-rich-mark').trim()]))"""


#: The files behind the marks have been read.
READY = "document.querySelector('.lp-rich-overlay[data-overlay-id=\"a_number\"]')?.dataset.status === 'verified'"


@pytest.fixture
def paper(evidence_host):  # noqa: F811
    """Two verified claims on page 1 of the paper: a sentence and a number."""
    root = _two_pdf_paper(evidence_host)
    claims = json.loads((root / "claims.json").read_text())
    anchors = json.loads((root / "manuscript.pdf-anchors.json").read_text())
    (root / "source-version.json").write_text(
        json.dumps(
            {
                "commit": COMMIT,
                "short": COMMIT[:7],
                "committed_at": "2026-12-23T01:39:45+09:00",
                "dirty": False,
            }
        )
    )
    first = claims["claims"][0]
    sentence = {**first, "claim_id": "a_sentence", "claim_type": "text"}
    number = {**first, "claim_id": "a_number", "claim_type": "value"}
    for claim in (sentence, number):
        claim.update(status="verified", display_group="verified")
        claim["anchor"] = {"page": 1, "bbox": [72, 600, 300, 620]}
    number["anchor"] = {"page": 1, "bbox": [72, 500, 300, 520]}
    claims["claims"] = [sentence, number]
    (root / "claims.json").write_text(json.dumps(claims))
    places = anchors.get("anchors", anchors)
    if isinstance(places, dict):
        for claim in (sentence, number):
            places[claim["claim_id"]] = claim["anchor"]
        (root / "manuscript.pdf-anchors.json").write_text(json.dumps(anchors))
    with_files(evidence_host)
    return root


def test_only_the_compared_number_is_marked_as_verified(paper, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        page.wait_for_function(READY)
        # Act
        colours = page.evaluate(COLOURS)
        _shot(page, "sentence-mark-neutral")
    # Assert
    assert colours == {"a_sentence": GREY, "a_number": GREEN}


def test_the_downloaded_pdf_carries_the_same_marks(paper, mounted_browser, tmp_path):  # noqa: F811
    # Arrange
    target = tmp_path / "highlighted.pdf"
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        page.wait_for_function(READY)
        page.locator(".lp-pdf-download details > summary").first.click()
        # Act
        with page.expect_download() as download:
            page.locator('[data-pdf-export="highlights"]').click()
        download.value.save_as(target)
    with pymupdf.open(target) as pdf:
        fills = [d["fill"] for d in pdf[0].get_drawings() if d.get("fill")]
    colours = {"#" + "".join(f"{round(c * 255):02x}" for c in fill) for fill in fills}
    # Assert
    assert {GREY, GREEN} <= colours, colours


def test_the_header_names_the_commit_the_bundle_records(paper, mounted_browser):  # noqa: F811
    # Arrange: the header names the reader's own day
    with _reader(mounted_browser, 1440, 900, timezone_id="Asia/Tokyo") as page:
        # Act
        shown = page.locator("[data-lp-paper-version]").first.inner_text()
    # Assert
    assert shown == "draft a1b2c3d · 2026-12-23"


def test_a_phone_header_leaves_the_version_to_the_page_below(paper, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 390, 844) as page:
        _wait_for_document(page, "manuscript")
        # Act
        visible = page.locator("[data-lp-paper-version]").first.is_visible()
        _shot(page, "phone-header-without-version")
    # Assert
    assert visible is False


def test_the_header_leaves_out_a_version_that_is_not_known(paper, mounted_browser):  # noqa: F811
    # Arrange
    (paper / "source-version.json").unlink()
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        # Act
        shown = page.locator("[data-lp-paper-version], .lp-panel-paper-version").count()
    # Assert
    assert shown == 0


def test_a_selected_sentence_keeps_a_light_tint(paper, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        mark = page.locator('.lp-rich-overlay[data-overlay-id="a_sentence"]').first
        # Act
        mark.click()
        page.wait_for_selector('.lp-rich-overlay[data-overlay-id="a_sentence"][aria-current="true"]')
        fill = mark.evaluate("(m) => getComputedStyle(m).backgroundColor")
        _shot(page, "sentence-selected-light")
    # Assert
    assert 0 < float(fill.rstrip(")").split("/")[-1]) <= 0.12, fill


def test_a_page_served_without_a_host_names_the_commit_too(paper):
    # Arrange: `scitex-live-paper serve` pins the bundle; no context on the request
    before = os.environ.get("SCITEX_LIVE_PAPER_BUNDLE")
    os.environ["SCITEX_LIVE_PAPER_BUNDLE"] = str(paper)
    # Act
    try:
        shown = _paper_version(None)["paper_version_label"]
    finally:
        os.environ.pop("SCITEX_LIVE_PAPER_BUNDLE")
        if before is not None:
            os.environ["SCITEX_LIVE_PAPER_BUNDLE"] = before
    # Assert
    assert shown == "draft a1b2c3d · 2026-12-23"
