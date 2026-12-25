"""A number printed twice: the page stays at the place that was pressed (no mocks)."""

from __future__ import annotations

import json

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import PAGE_AT_TOP, _reader, _twelve_page_paper

LATER = ".lp-rich-overlay[data-overlay-id=value] >> nth=-1"


def _printed_twice(host):
    anchors = _twelve_page_paper(host) / "pdf-anchors.json"
    recorded = json.loads(anchors.read_text())
    recorded["anchors"]["value"]["occurrences"] = [
        {"page": 1, "bbox": [72, 690, 200, 730]},
        {"page": 6, "bbox": [72, 600, 200, 640]},
    ]
    anchors.write_text(json.dumps(recorded))


def test_choosing_the_open_claim_leaves_the_page_where_it_was_pressed(evidence_host, mounted_browser):  # noqa: F811
    # Arrange: page 6 is on view, and the number there is pressed.
    _printed_twice(evidence_host)
    with _reader(mounted_browser, width=1400, height=900) as page:
        page.evaluate(
            """() => document.querySelectorAll('#live-paper-pdf > *')[5].scrollIntoView({behavior: 'instant'})"""
        )
        page.wait_for_function("() => document.querySelectorAll('#live-paper-pdf > *')[5].querySelector('.lp-rich-overlay')")
        page.locator(LATER).click()
        page.wait_for_selector(".lp-claim-detail")
        page.wait_for_timeout(500)
        before = page.evaluate(PAGE_AT_TOP)
        # Act: the same claim, chosen in the list beside the paper.
        page.locator("#lp-all-claims-tab").click()
        page.locator("#lp-all-claims-panel li:visible").first.click()
        page.wait_for_timeout(1500)
        after = page.evaluate(PAGE_AT_TOP)
    # Assert
    assert (before, after) == (6, 6)


def test_the_panel_names_every_page_the_number_is_printed_on(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _printed_twice(evidence_host)
    with _reader(mounted_browser, width=1400, height=900) as page:
        page.evaluate(
            """() => document.querySelectorAll('#live-paper-pdf > *')[5].scrollIntoView({behavior: 'instant'})"""
        )
        page.wait_for_function("() => document.querySelectorAll('#live-paper-pdf > *')[5].querySelector('.lp-rich-overlay')")
        # Act: the number on page 6 is pressed.
        page.locator(LATER).click()
        page.wait_for_selector(".lp-claim-detail")
        pages = page.locator(".lp-claim-detail-document").all_inner_texts()
        source_line = page.locator(".lp-claim-detail-where").count()
    # Assert
    assert (pages, source_line) == (["Printed in: Main text, pages 1, 6"], 0)
