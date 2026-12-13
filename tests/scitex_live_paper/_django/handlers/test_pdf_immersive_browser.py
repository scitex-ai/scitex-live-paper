"""The host's immersive contract (immersive.js), in Chromium (no mocks).

A real mounted Django server and the real reader on a phone, inside a host
page that honours the contract the way the hub does: while <html> carries
``data-stx-immersive`` it hides its header and its floating dock. Scrolling
the paper down asks for it and the paper refits to the freed height (at least
90% of the screen, also in a 580 px in-app browser); scrolling up or a tap at
the top edge gives the chrome back. The full-screen view asks for it too.
Desktop never asks.
"""

from __future__ import annotations

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_enlarge_browser import _full_screen, _twelve_page_paper
from .test_pdf_full_screen_button_browser import SHARE
from .test_pdf_phone_layout_browser import DOCK, HOST, HOST_HEADER, _phone
from .test_pdf_reader_pages_browser import _reader, _shot

IMMERSIVE = "document.documentElement.getAttribute('data-stx-immersive')"

#: The host's side of the contract, as the hub's stylesheet (header, dock) and
#: the SDK's (its app header) state it.
HONOUR = """() => {
  const style = document.createElement('style');
  style.textContent = ':root[data-stx-immersive] body > header, :root[data-stx-immersive] body > nav,'
    + ' :root[data-stx-immersive] .stx-app-header { display: none !important; }';
  document.head.append(style);
}"""


def _host(page):
    page.evaluate(HOST, [HOST_HEADER, DOCK])
    page.evaluate(HONOUR)
    page.wait_for_timeout(1_500)


def _scroll(page, by):
    """Scroll the paper in small steps, as a finger does."""
    for _ in range(6):
        page.evaluate(
            "(dy) => { document.querySelector('.lp-reader-document').scrollTop += dy; }",
            by / 6,
        )
        page.wait_for_timeout(60)
    page.wait_for_timeout(600)


@pytest.mark.parametrize("height", [664, 580], ids=["iphone13", "inapp580"])
def test_scrolling_down_on_a_phone_gives_the_paper_nine_tenths(
    evidence_host, mounted_browser, height
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, height) as page:
        _host(page)
        _scroll(page, 200)
        before = page.evaluate(SHARE)
        # Act
        _scroll(page, 400)
        state = page.evaluate(IMMERSIVE)
        after = page.evaluate(SHARE)
        _shot(page, f"phone-immersive-scrolled-{height}")
    # Assert: the host hid its chrome and the paper took the height.
    assert (state, after >= 0.90) == ("scroll", True), (before, after)


def test_scrolling_up_gives_the_host_chrome_back(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, 664) as page:
        _host(page)
        _scroll(page, 900)
        # Act
        _scroll(page, -200)
        state = page.evaluate(IMMERSIVE)
    # Assert
    assert state is None


def test_a_tap_at_the_top_edge_gives_the_host_chrome_back(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, 664) as page:
        _host(page)
        _scroll(page, 900)
        # Act
        page.touchscreen.tap(195, 10)
        page.wait_for_timeout(600)
        state = page.evaluate(IMMERSIVE)
    # Assert
    assert state is None


def test_the_full_screen_view_asks_for_immersion_until_it_closes(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(1_000)
        # Act: open, then leave.
        _full_screen(page)
        opened = page.evaluate(IMMERSIVE)
        _full_screen(page)
        closed = page.evaluate(IMMERSIVE)
    # Assert
    assert (opened, closed) == ("full", None)


def test_scrolling_on_desktop_never_hides_the_host_chrome(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(1_000)
        # Act
        _scroll(page, 900)
        state = page.evaluate(IMMERSIVE)
    # Assert
    assert state is None
