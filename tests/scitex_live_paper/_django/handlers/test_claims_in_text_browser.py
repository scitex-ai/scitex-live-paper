"""Numbers that are not in this version of the text are not counted, in Chromium.

A real mounted Django server and the real reader over a synthetic bundle with two
PDFs (``_two_pdf_bundle``, no mocks): of its four registered claims ``unplaced``
is printed in neither PDF. It is left out of every count, listed apart in plain
words, and never given a place in the text.
"""

from __future__ import annotations

import json

from .test_evidence_pages import evidence_host, with_files  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot
from .test_pdf_supplementary_browser import _two_pdf_paper


def _open_notes(page):
    notes = page.locator(".lp-in-text-notes")
    notes.wait_for()
    page.wait_for_selector("#live-paper-live-checked")
    return notes


def test_the_counts_leave_out_a_number_gone_from_the_text(evidence_host, mounted_browser):
    # Arrange
    _two_pdf_paper(evidence_host)
    with_files(evidence_host)
    # Act
    with _reader(mounted_browser, 1440, 900) as page:
        notes = _open_notes(page)
        notes.locator("summary").click()
        _shot(page, "in-text-gone")
        shown = (
            page.locator("#lp-all-claims-tab").inner_text(),
            page.locator('.lp-claim-summary-state[data-group="verified"]').inner_text(),
            page.locator('.lp-claim[data-claim-id="unplaced"]').count(),
            notes.locator("summary").inner_text(),
            page.lp_errors,
        )
    # Assert
    assert shown == (
        "All claims (3)",
        "Verified (3/3)",
        0,
        "1 registered claim is not in this version of the text (not counted)",
        [],
    )


def test_a_number_gone_from_the_text_is_shown_without_a_place(evidence_host, mounted_browser):
    # Arrange
    _two_pdf_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        notes = _open_notes(page)
        notes.locator("summary").click()
        # Act
        notes.locator('button[data-claim-id="unplaced"]').click()
        pane = page.locator(".lp-claim-detail")
        pane.wait_for()
        _shot(page, "in-text-gone-detail")
        text = pane.evaluate("(node) => node.textContent")
    # Assert
    assert (
        "Registered, but not in this version of the text" in text,
        "paper.tex" in text,
        "verified" in text.lower(),
    ) == (True, False, False)


def _unplaced_lines(mounted_browser, shot):
    with _reader(mounted_browser, 1440, 900) as page:
        _open_notes(page)
        _shot(page, shot)
        return page.locator(".lp-claims-unplaced").all_inner_texts()


def test_a_paper_that_can_be_read_has_no_such_line(evidence_host, mounted_browser):
    # Arrange
    _two_pdf_paper(evidence_host)
    # Act
    lines = _unplaced_lines(mounted_browser, "in-text-known")
    # Assert
    assert lines == []


def test_a_paper_that_cannot_be_read_says_so(evidence_host, mounted_browser):
    # Arrange: without the anchors files nothing records where numbers are printed.
    root = _two_pdf_paper(evidence_host)
    for name in ("manuscript", "supplementary"):
        (root / f"{name}.pdf-anchors.json").unlink()
    # Act
    lines = _unplaced_lines(mounted_browser, "in-text-unknown")
    # Assert
    assert lines == [
        "It could not be checked whether 4 claims stand in this version of the text."
    ]


def test_a_paper_whose_numbers_are_all_gone_claims_nothing(evidence_host, mounted_browser):
    # Arrange: only the removed number is still registered.
    root = _two_pdf_paper(evidence_host)
    record = json.loads((root / "claims.json").read_text())
    record["claims"] = [c for c in record["claims"] if c["claim_id"] == "unplaced"]
    (root / "claims.json").write_text(json.dumps(record))
    # Act
    with _reader(mounted_browser, 1440, 900) as page:
        page.locator(".lp-in-text-notes").wait_for()
        page.wait_for_selector("#live-paper-live-checked", state="attached")
        _shot(page, "in-text-none-left")
        shown = (
            page.locator("#live-paper-live-checked").is_visible(),
            page.locator(".lp-no-claims").inner_text(),
        )
    # Assert
    assert shown == (False, "No claim is registered in this version of the text.")
