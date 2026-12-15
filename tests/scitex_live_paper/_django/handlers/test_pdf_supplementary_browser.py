"""The reader with a supplement, in Chromium (no mocks).

A real mounted Django server and the real reader over a synthetic bundle with
two PDFs (``_two_pdf_bundle``: no paper data). Checks: a Main / Supplementary
switch shows above the paper; each document carries the marks of the claims
printed in it; choosing a supplement-only claim in the claims list opens the
supplement on its page with its mark selected, and the claim pane says where
it is printed; the switch back shows the main text's marks again; the
Citations tab counts each registered citation once, though one is cited in
both PDFs.
"""

from __future__ import annotations

import shutil

from ..._two_pdf_bundle import write_two_pdf_bundle
from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

#: The selected mark of claim *id*: its page, and whether it lies inside the
#: reader's visible scroll box.
MARK_SHOWN = """(id) => {
  const box = document.querySelector('.lp-reader-document').getBoundingClientRect();
  const mark = document.querySelector(`.lp-rich-overlay[data-overlay-id="${id}"][aria-current="true"]`);
  if (!mark) return null;
  const r = mark.getBoundingClientRect();
  const slots = [...document.querySelectorAll('#live-paper-pdf > *')];
  return { page: slots.findIndex((slot) => slot.contains(mark)) + 1,
           inView: r.top >= box.top && r.bottom <= box.bottom };
}"""

#: Claim ids marked on the rendered pages, per page.
MARKS = """() => [...document.querySelectorAll('#live-paper-pdf > *')].map((slot) =>
  [...new Set([...slot.querySelectorAll('.lp-rich-overlay')].map((o) => o.dataset.overlayId))].sort())"""


def _two_pdf_paper(host):
    root = host.roots["alice"]
    for stale in ("pdf-anchors.json", "manuscript.pdf-anchors.json"):
        (root / stale).unlink(missing_ok=True)
    built = write_two_pdf_bundle(root.parent / "two-pdf")
    for item in built.iterdir():
        shutil.copyfile(item, root / item.name)
    return root


def _wait_for_document(page, document):
    page.wait_for_function(
        "(d) => document.querySelector('#live-paper-root').dataset.document === d",
        arg=document,
    )
    page.wait_for_selector("#live-paper-pdf .stx-pdf-page canvas")
    page.wait_for_timeout(600)


def _all_pages_marks(page):
    """Visit every page so each is rendered, and collect its marks."""
    count = page.locator("#live-paper-pdf > *").count()
    marks = []
    for number in range(1, count + 1):
        page.evaluate(
            """(n) => { const s = document.querySelector('.lp-reader-document');
            const slot = document.querySelectorAll('#live-paper-pdf > *')[n - 1];
            s.scrollTop += slot.getBoundingClientRect().top - s.getBoundingClientRect().top; }""",
            number,
        )
        page.wait_for_timeout(400)
        marks.append(page.evaluate(MARKS)[number - 1])
    return marks


def test_each_document_shows_the_marks_of_the_claims_printed_in_it(
    evidence_host, mounted_browser
):
    # Arrange
    _two_pdf_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        buttons = page.locator(".lp-document-switch button").all_inner_texts()
        main = _all_pages_marks(page)
        # Act
        page.locator(
            ".lp-document-switch button[data-document='supplementary']"
        ).click()
        _wait_for_document(page, "supplementary")
        _shot(page, "supplementary-switch-desktop")
        supplement = _all_pages_marks(page)
        errors = page.lp_errors
    # Assert
    assert (buttons, main, supplement, errors) == (
        ["Main", "Supplementary"],
        [["main_only"], ["both"], []],
        [["both"], ["supp_only"], []],
        [],
    )


def test_a_supplement_claim_in_the_list_opens_the_supplement_at_its_mark(
    evidence_host, mounted_browser
):
    # Arrange
    _two_pdf_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        # Act
        page.locator(".lp-claim[data-claim-id='supp_only']").click()
        _wait_for_document(page, "supplementary")
        page.wait_for_selector(
            ".lp-rich-overlay[data-overlay-id='supp_only'][aria-current='true']"
        )
        _shot(page, "supplementary-claim-jump-desktop")
        observed = {
            "pressed": page.locator(
                ".lp-document-switch button[aria-pressed='true']"
            ).inner_text(),
            "mark": page.evaluate(MARK_SHOWN, "supp_only"),
            "printed_in": page.locator(".lp-claim-detail-document").inner_text(),
            "errors": page.lp_errors,
        }
    # Assert
    assert observed == {
        "pressed": "Supplementary",
        "mark": {"page": 2, "inView": True},
        "printed_in": "Printed in: Supplementary, page 2",
        "errors": [],
    }


def test_a_main_text_claim_brings_the_reader_back_from_the_supplement(
    evidence_host, mounted_browser
):
    # Arrange: reading the supplement.
    _two_pdf_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        page.locator(
            ".lp-document-switch button[data-document='supplementary']"
        ).click()
        _wait_for_document(page, "supplementary")
        # Act
        page.locator(".lp-claim[data-claim-id='main_only']").click()
        _wait_for_document(page, "manuscript")
        page.wait_for_selector(".lp-rich-overlay[data-overlay-id='main_only'][aria-current='true']")
        observed = (
            page.evaluate(MARK_SHOWN, "main_only"),
            page.locator(".lp-claim-detail-document").inner_text(),
            page.lp_errors,
        )
    # Assert
    assert observed == ({"page": 1, "inView": True}, "Printed in: Main text, page 1", [])


def test_the_citations_tab_counts_a_reference_cited_in_both_pdfs_once(
    evidence_host, mounted_browser
):
    # Arrange
    _two_pdf_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        _wait_for_document(page, "manuscript")
        # Act
        page.locator("#lp-claim-type-citation").click()
        page.wait_for_timeout(300)
        observed = (
            page.locator("#lp-claim-type-citation").inner_text(),
            page.locator(".lp-citations-list .lp-citation-row").count(),
        )
    # Assert: three registered citation claims, three verdicts (k2 once).
    assert (observed[1], "3" in observed[0]) == (3, True)
