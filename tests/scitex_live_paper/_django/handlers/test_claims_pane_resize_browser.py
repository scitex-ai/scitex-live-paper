"""The claims pane folds, unfolds and keeps a dragged width, in Chromium (no mocks).

A real mounted Django server and the real reader, page rail | paper | claims:
folding the claims pane to its strip widens the paper and unfolding narrows it
back; dragging the pane's inner edge sets its width, which a reload keeps
(this browser's storage) and a double click returns to the default.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper

WIDTHS = """() => ({
  paper: document.querySelector('.lp-reader-document').getBoundingClientRect().width,
  claims: document.querySelector('#live-paper-claims').getBoundingClientRect().width,
  folded: document.querySelector('#live-paper-claims').hasAttribute('data-pane-folded'),
  order: [...document.querySelector('.lp-reader-workspace').children]
    .filter((e) => !e.hidden && !e.matches('.lp-claims-resize') && e.getBoundingClientRect().width > 0)
    .sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left)
    .map((e) => e.id || e.className.split(' ')[0]),
})"""


def _ready(page):
    page.locator("#live-paper-claims:not([hidden])").wait_for()
    page.wait_for_timeout(400)


def test_folding_the_claims_pane_widens_the_paper_and_unfolding_restores_it(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_280, 800) as page:
        _ready(page)
        before = page.evaluate(WIDTHS)
        # Act: the edge's button folds; the strip's tab unfolds.
        page.get_by_role("button", name="Hide claims pane").click()
        page.wait_for_timeout(300)
        folded = page.evaluate(WIDTHS)
        _shot(page, "claims-pane-folded-1280x800")
        page.get_by_role("button", name="Show claims pane").click()
        page.wait_for_timeout(300)
        unfolded = page.evaluate(WIDTHS)
        errors = page.lp_errors
    # Assert: rail | paper | claims; folded, the pane is a thin strip and the
    # paper takes its width; unfolded, both return.
    assert (
        before["order"],
        folded["folded"],
        folded["claims"] <= 40,
        folded["paper"] - before["paper"] >= before["claims"] - 60,
        abs(unfolded["paper"] - before["paper"]) <= 2,
        errors,
    ) == (
        ["live-paper-navigation", "lp-manuscript-pane", "live-paper-claims"],
        True,
        True,
        True,
        True,
        [],
    ), (before, folded, unfolded)


def test_a_dragged_claims_width_is_kept_after_a_reload_and_reset_by_a_double_click(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_280, 800) as page:
        _ready(page)
        before = page.evaluate(WIDTHS)
        edge = page.locator(".lp-claims-resize").bounding_box()
        x, y = edge["x"] + edge["width"] / 2, edge["y"] + edge["height"] / 2
        # Act: drag the inner edge 120 px toward the paper, then reload.
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x - 60, y, steps=4)
        page.mouse.move(x - 120, y, steps=4)
        page.mouse.up()
        page.wait_for_timeout(300)
        dragged = page.evaluate(WIDTHS)
        page.reload()
        page.wait_for_selector("#live-paper-pdf .stx-pdf-page canvas")
        _ready(page)
        reloaded = page.evaluate(WIDTHS)
        _shot(page, "claims-pane-resized-1280x800")
        page.locator(".lp-claims-resize").dblclick()
        page.wait_for_timeout(300)
        page.reload()
        page.wait_for_selector("#live-paper-pdf .stx-pdf-page canvas")
        _ready(page)
        reset = page.evaluate(WIDTHS)
        errors = page.lp_errors
    # Assert: about 120 px wider (the paper narrower by as much), the same
    # after a reload, and the default width again after a double click.
    assert (
        abs(dragged["claims"] - before["claims"] - 120) <= 8,
        abs(before["paper"] - dragged["paper"] - 120) <= 8,
        abs(reloaded["claims"] - dragged["claims"]) <= 2,
        abs(reset["claims"] - before["claims"]) <= 2,
        errors,
    ) == (True, True, True, True, []), (before, dragged, reloaded, reset)
