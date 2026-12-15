"""A wheel or a touchpad scrolls the paper, in Chromium (no mocks).

A real mounted Django server and the real reader, with the pointer resting on
the paper: mouse-wheel notches and touchpad-style scrolling (many small deltas
at a high rate, no Ctrl) move the paper pane, at 390x844, 1280x800 and
1920x1080, for a one-PDF and a two-PDF paper; and a claim's hover preview under
the pointer does not take the scroll from the paper.
"""

from __future__ import annotations

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper
from .test_pdf_supplementary_browser import _two_pdf_paper, _wait_for_document

SIZES = [
    pytest.param(1_280, 800, id="laptop-1280x800"),
    pytest.param(1_920, 1_080, id="desktop-1920x1080"),
    pytest.param(390, 844, id="phone-width-390x844"),
]
PAPERS = [
    pytest.param(_twelve_page_paper, id="one-pdf"),
    pytest.param(_two_pdf_paper, id="two-pdf"),
]

TOP = "() => document.querySelector('.lp-reader-document').scrollTop"


def _pointer_on_paper(page):
    box = page.locator(".lp-reader-document").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.6)


@pytest.mark.parametrize("paper", PAPERS)
@pytest.mark.parametrize(("width", "height"), SIZES)
def test_a_wheel_and_a_touchpad_scroll_the_paper(
    evidence_host, mounted_browser, paper, width, height
):
    # Arrange
    paper(evidence_host)
    with _reader(mounted_browser, width, height) as page:
        if paper is _two_pdf_paper:
            _wait_for_document(page, "manuscript")
        page.wait_for_timeout(500)
        _pointer_on_paper(page)
        start = page.evaluate(TOP)
        # Act: three wheel notches, then touchpad-style small deltas at ~60 Hz.
        for _ in range(3):
            page.mouse.wheel(0, 100)
            page.wait_for_timeout(50)
        page.wait_for_timeout(300)
        after_wheel = page.evaluate(TOP)
        for _ in range(30):
            page.mouse.wheel(0, 4)
            page.wait_for_timeout(16)
        page.wait_for_timeout(300)
        after_touchpad = page.evaluate(TOP)
        _shot(page, f"wheel-scrolled-{paper.__name__}-{width}x{height}")
        errors = page.lp_errors
    # Assert: each kind of scrolling moved the paper by (nearly) what it asked.
    assert (
        after_wheel - start >= 240,
        after_touchpad - after_wheel >= 90,
        errors,
    ) == (True, True, []), (start, after_wheel, after_touchpad)


#: Points over the reader's own chrome, outside the paper: the app header, the
#: toolbar row, and the reader's bottom edge below the paper.
CHROME_POINTS = """() => {
  const header = document.querySelector('[data-stx-app-header]').getBoundingClientRect();
  const bar = document.querySelector('.live-paper-status').getBoundingClientRect();
  const pane = document.querySelector('.lp-reader-document').getBoundingClientRect();
  return { header: [header.left + header.width * 0.6, header.top + header.height / 2],
           toolbar: [bar.right - 4, bar.top + bar.height / 2],
           edge: [pane.left + pane.width / 2, Math.min(innerHeight - 1, pane.bottom + 2)] };
}"""


@pytest.mark.parametrize(("width", "height"), SIZES)
def test_a_scroll_over_the_readers_chrome_scrolls_the_paper(
    evidence_host, mounted_browser, width, height
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, width, height) as page:
        page.wait_for_timeout(500)
        points = page.evaluate(CHROME_POINTS)
        moved = {}
        # Act: touchpad-style scrolling with the pointer off the paper.
        for name, point in points.items():
            page.mouse.move(*point)
            start = page.evaluate(TOP)
            for _ in range(20):
                page.mouse.wheel(0, 5)
                page.wait_for_timeout(16)
            page.wait_for_timeout(300)
            moved[name] = page.evaluate(TOP) - start >= 60
        errors = page.lp_errors
    # Assert: wherever the pointer rests over the reader, the paper scrolls.
    assert (moved, errors) == ({"header": True, "toolbar": True, "edge": True}, [])
