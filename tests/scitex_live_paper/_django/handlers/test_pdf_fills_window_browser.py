"""The paper fills the window below the header, in Chromium (no mocks).

A real mounted Django server and the real reader over a real 12-page PDF, on
a laptop, a large desktop and a phone, with a hub-like dock floating over the
bottom of the window: the paper pane takes at least 85% of the height below
the app header, the page itself never scrolls (only the paper pane does), and
the Main / Supplementary switch of a two-PDF paper stays in view however far
the paper scrolls.
"""

from __future__ import annotations

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper
from .test_pdf_supplementary_browser import _two_pdf_paper, _wait_for_document

SIZES = [
    pytest.param(1_280, 800, {}, id="laptop-1280x800"),
    pytest.param(1_440, 900, {}, id="laptop-1440x900"),
    pytest.param(1_920, 1_080, {}, id="desktop-1920x1080"),
    pytest.param(390, 844, {"is_mobile": True, "has_touch": True}, id="phone-390x844"),
]

#: A hub's dock: a narrow pill floating 10 px above the bottom edge.
ADD_DOCK = """() => { const dock = document.createElement('nav');
  Object.assign(dock.style, { position: 'fixed', bottom: '10px', left: '50%',
    width: '94px', marginLeft: '-47px', height: '44px', background: '#333', zIndex: 10050 });
  document.body.append(dock); }"""

#: The paper pane against the window: the room the host gives the app below
#: its header (to the window's bottom, or to the end of the host's content
#: area when it stops short of it), the pane's height, and whether the page
#: itself scrolls.
FIT = """() => {
  const header = document.querySelector('[data-stx-app-header]').getBoundingClientRect();
  const pane = document.querySelector('.lp-reader-document').getBoundingClientRect();
  const shell = document.querySelector('#live-paper-root').closest('#main-content');
  const end = Math.min(innerHeight, shell ? shell.getBoundingClientRect().bottom : innerHeight);
  return { room: end - header.bottom, end, pane: pane.height, top: pane.top,
           bottom: pane.bottom, window: innerHeight,
           pageScrolls: document.scrollingElement.scrollHeight > innerHeight + 1 };
}"""


@pytest.mark.parametrize(("width", "height", "device"), SIZES)
def test_the_paper_fills_the_window_below_the_header(
    evidence_host, mounted_browser, width, height, device
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, width, height, **device) as page:
        # Act: a dock floats in over the bottom of the window, after the reader.
        page.evaluate(ADD_DOCK)
        page.wait_for_timeout(1_000)
        _shot(page, f"paper-fills-window-{width}x{height}")
        fit = page.evaluate(FIT)
        errors = page.lp_errors
    # Assert: the paper takes >= 85% of the room below the header and runs to
    # its end, under the dock; the page itself does not scroll.
    assert (
        fit["pane"] >= 0.85 * fit["room"],
        fit["bottom"] >= fit["end"] - 8,
        fit["pageScrolls"],
        errors,
    ) == (True, True, False, []), str(fit)


@pytest.mark.parametrize(("width", "height", "device"), SIZES)
def test_no_strip_of_the_window_stays_empty_below_the_three_panes(
    evidence_host, mounted_browser, width, height, device
):
    # Arrange: the page as this package serves it, with no host's header or dock around it.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, width, height, **device) as page:
        page.wait_for_timeout(500)
        # Act
        _shot(page, f"no-empty-strip-{width}x{height}")
        fit = page.evaluate(FIT)
    # Assert
    assert fit["window"] - fit["bottom"] <= 8, str(fit)


@pytest.mark.parametrize(("width", "height", "device"), SIZES)
def test_a_two_pdf_paper_still_fills_the_window_below_the_header(
    evidence_host, mounted_browser, width, height, device
):
    # Arrange: a paper with a supplement, so the Main / Supplementary switch shows.
    _two_pdf_paper(evidence_host)
    with _reader(mounted_browser, width, height, **device) as page:
        _wait_for_document(page, "manuscript")
        # Act
        page.evaluate(ADD_DOCK)
        page.wait_for_timeout(1_000)
        _shot(page, f"two-pdf-fills-window-{width}x{height}")
        fit = page.evaluate(FIT)
        errors = page.lp_errors
    # Assert: the switch costs the paper no height: still >= 85% of the room.
    assert (
        fit["pane"] >= 0.85 * fit["room"],
        fit["bottom"] >= fit["end"] - 8,
        fit["pageScrolls"],
        errors,
    ) == (True, True, False, []), str(fit)


#: The switch is in the window, outside the paper's scroll box (in the toolbar
#: row on a wide reader, over the paper's corner on a narrow one), and is what
#: a tap at its centre hits.
SWITCH_SHOWN = """() => {
  const pane = document.querySelector('.lp-reader-document');
  const button = document.querySelector('.lp-document-switch button[data-document="supplementary"]');
  const r = button.getBoundingClientRect();
  const hit = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
  return { inView: r.top >= 0 && r.bottom <= innerHeight && !pane.contains(button),
           hit: hit === button };
}"""


@pytest.mark.parametrize(("width", "height", "device"), SIZES)
def test_the_document_switch_stays_in_view_while_the_paper_scrolls(
    evidence_host, mounted_browser, width, height, device
):
    # Arrange
    _two_pdf_paper(evidence_host)
    with _reader(mounted_browser, width, height, **device) as page:
        _wait_for_document(page, "manuscript")
        # Act: scroll the paper to its end.
        page.evaluate(
            "() => { const s = document.querySelector('.lp-reader-document'); s.scrollTop = s.scrollHeight; }"
        )
        page.wait_for_timeout(600)
        _shot(page, f"document-switch-scrolled-{width}x{height}")
        shown = page.evaluate(SWITCH_SHOWN)
        page.locator(
            ".lp-document-switch button[data-document='supplementary']"
        ).click()
        _wait_for_document(page, "supplementary")
        pressed = page.locator(
            ".lp-document-switch button[aria-pressed='true']"
        ).inner_text()
        errors = page.lp_errors
    # Assert: still in view and on top after scrolling; it still switches.
    assert (shown, pressed, errors) == (
        {"inView": True, "hit": True},
        "Supplementary",
        [],
    )
