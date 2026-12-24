"""A PDF that is already dark is shown as it is in the dark reader, in Chromium.

The dark reader inverts a paper's pages. A manuscript compiled with a dark page
would be turned light by that, and its white figures black. A real mounted
Django server, the real reader and real PDFs (no mocks); the colours are read
from a screenshot, so they are what the reader sees.
"""

from __future__ import annotations

import pymupdf
import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

DARK = (0.118, 0.118, 0.118)
PAGE = ".live-paper-pdf .stx-pdf-page > canvas"
RAIL = "#live-paper-navigation .rpdf-nav-pages canvas"


def _paper(host, page_colour, pages=1):
    """One white figure in the middle of each page; *page_colour* None: plain paper."""
    document = pymupdf.open()
    for _ in range(pages):
        page = document.new_page()
        if page_colour:
            page.draw_rect(page.rect, color=None, fill=page_colour)
        page.draw_rect(pymupdf.Rect(150, 300, 450, 500), color=(0, 0, 0), fill=(1, 1, 1))
    document.save(host.roots["alice"] / "manuscript.pdf")


def _tones(page, selector):
    """``(page, figure)``: "light" or "dark", as painted on the screen."""
    page.wait_for_timeout(1_500)
    box = page.locator(selector).first.bounding_box()
    shot = pymupdf.Pixmap(page.screenshot())

    def tone(x, y):
        pixel = shot.pixel(int(box["x"] + box["width"] * x), int(box["y"] + box["height"] * y))
        return "light" if sum(pixel[:3]) > 382 else "dark"

    return tone(0.1, 0.1), tone(0.5, 0.45)


@pytest.mark.parametrize(
    ("page_colour", "scheme", "seen"),
    [
        (DARK, "dark", ("dark", "light")),
        (DARK, "light", ("dark", "light")),
        (None, "dark", ("dark", "dark")),
        (None, "light", ("light", "light")),
    ],
)
@pytest.mark.parametrize("selector", [PAGE, RAIL])
def test_only_a_light_page_is_turned_dark(
    evidence_host, mounted_browser, page_colour, scheme, seen, selector  # noqa: F811
):
    # Arrange
    _paper(evidence_host, page_colour)
    # Act
    with _reader(mounted_browser, 1_440, 900, color_scheme=scheme) as page:
        tones = _tones(page, selector)
        _shot(page, f"{'dark' if page_colour else 'plain'}-file-{scheme}")
    # Assert
    assert tones == seen
