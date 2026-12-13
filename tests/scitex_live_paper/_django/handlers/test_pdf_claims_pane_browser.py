"""The claims pane folds to the right edge (claims-pane.js), in Chromium (no mocks).

A real mounted Django server and the real reader over a real 12-page PDF on
common desktop windows: C (or the pane's tab) folds the pane to a slim strip
at the right edge, the paper takes the freed width, the choice survives a
reload, and one whole page shows at load without scrolling, with the pane
open or folded.
"""

from __future__ import annotations

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_enlarge_browser import _twelve_page_paper
from .test_pdf_reader_pages_browser import _reader, _shot

WIDTHS = """() => ({
  pane: Math.round(document.querySelector('#live-paper-claims').getBoundingClientRect().width),
  paper: Math.round(document.querySelector('.lp-reader-document').getBoundingClientRect().width),
})"""

#: The first page lies wholly inside the paper's scroll box, unscrolled.
WHOLE_PAGE = """() => {
  const box = document.querySelector('.lp-reader-document').getBoundingClientRect();
  const page = document.querySelector('#live-paper-pdf > *').getBoundingClientRect();
  return page.top >= box.top - 1 && page.bottom <= box.bottom + 1 && page.height > 0;
}"""


def _fold_with_c(page):
    page.locator("body").click(position={"x": 2, "y": 2})
    page.keyboard.press("c")
    page.wait_for_timeout(800)


def test_c_folds_the_claims_pane_and_the_paper_takes_the_width(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        page.wait_for_timeout(1_000)
        before = page.evaluate(WIDTHS)
        # Act
        _fold_with_c(page)
        after = page.evaluate(WIDTHS)
        _shot(page, "claims-pane-folded-1440")
    # Assert: a slim strip stays; the paper gains what the pane gave up.
    assert (after["pane"] <= 30, after["paper"] > before["paper"] + 200) == (True, True)


def test_the_folded_tab_runs_the_height_of_the_paper(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        page.wait_for_timeout(1_000)
        # Act
        _fold_with_c(page)
        heights = page.evaluate("""() => [
          document.querySelector('.lp-claims-fold').getBoundingClientRect().height,
          document.querySelector('.lp-reader-document').getBoundingClientRect().height]""")
    # Assert: a strip along the edge, not a chip.
    assert heights[0] >= 0.8 * heights[1], heights


def test_the_tab_brings_the_folded_pane_back(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        page.wait_for_timeout(1_000)
        _fold_with_c(page)
        # Act
        page.get_by_role("button", name="Show claims pane").click()
        page.wait_for_timeout(800)
        width = page.evaluate(WIDTHS)["pane"]
    # Assert
    assert width >= 270


def test_the_fold_is_remembered_across_a_reload(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1440, 900) as page:
        page.wait_for_timeout(1_000)
        _fold_with_c(page)
        # Act
        page.reload(wait_until="domcontentloaded")
        page.locator(".lp-reader-document canvas").first.wait_for()
        page.wait_for_timeout(1_000)
        width = page.evaluate(WIDTHS)["pane"]
    # Assert
    assert width <= 30


@pytest.mark.parametrize("folded", [False, True], ids=["pane-open", "pane-folded"])
@pytest.mark.parametrize(
    "size", [(1366, 768), (1440, 900), (1920, 1080)], ids=["1366", "1440", "1920"]
)
def test_one_whole_page_shows_at_load_on_common_desktops(
    evidence_host, mounted_browser, size, folded
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, *size) as page:
        page.wait_for_timeout(1_000)
        if folded:
            _fold_with_c(page)
        # Act
        whole = page.evaluate(WHOLE_PAGE)
        _shot(page, f"whole-page-{size[0]}-{'folded' if folded else 'open'}")
    # Assert
    assert whole
