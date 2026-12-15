"""The reader on a phone gives the paper the screen (reader-layout.js, pdf-viewer.js).

A real mounted Django server and the real reader, on an iPhone 13 viewport with
a host page around it: a header above the app and a dock floating over the
bottom of the window, as the hub draws them. The paper runs on under the dock
and still scrolls its last line clear of it; turned sideways, the phone fits
the page to the width rather than shrinking it to the pane's height.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_enlarge_browser import _twelve_page_paper
from .test_pdf_reader_pages_browser import _reader, _shot

#: The hub's header above the app and its floating dock, in CSS px.
HOST_HEADER = 64
DOCK = 60

HOST = """([header, dock]) => {
  const bar = document.createElement('header');
  bar.style.cssText = `height:${header}px;flex:none;background:#eef0f3`;
  document.body.prepend(bar);
  const pill = document.createElement('nav');
  Object.assign(pill.style, { position: 'fixed', bottom: '10px', left: '50%',
    width: '180px', marginLeft: '-90px', height: dock + 'px', background: '#333',
    borderRadius: '30px', zIndex: 10050 });
  document.body.append(pill);
}"""

MEASURE = """() => {
  const pane = document.querySelector('.lp-reader-document').getBoundingClientRect();
  const page = document.querySelector('#live-paper-pdf > :first-child').getBoundingClientRect();
  return { top: pane.top, bottom: pane.bottom, width: pane.width,
    page: page.width, window: innerHeight };
}"""


def _phone(browser, width, height):
    return _reader(browser, width, height, is_mobile=True, has_touch=True)


def test_on_a_phone_the_paper_takes_most_of_the_screen_and_clears_the_dock(
    evidence_host, mounted_browser
):
    # Arrange: twelve pages, so there is a last line to reach.
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, 664) as page:
        page.evaluate(HOST, [HOST_HEADER, DOCK])
        page.wait_for_timeout(1_500)
        # Act
        pane = page.evaluate(MEASURE)
        _shot(page, "phone-paper-under-dock")
        # Scrolling down hides the host's chrome and the paper grows; the
        # reader goes on scrolling until the paper's end.
        for _ in range(2):
            page.locator(".lp-reader-document").evaluate(
                "node => { node.scrollTop = node.scrollHeight; }"
            )
            page.wait_for_timeout(800)
        last = page.evaluate(
            """() => { const pages = document.querySelectorAll('#live-paper-pdf > *');
              return pages[pages.length - 1].getBoundingClientRect().bottom; }"""
        )
        dock = page.evaluate(
            "document.body.lastElementChild.getBoundingClientRect().top"
        )
        errors = page.lp_errors
    # Assert: the paper runs on under the dock (past its middle), takes
    # at least 65% of it, and its last page scrolls clear of the dock.
    assert (
        pane["bottom"] > dock + DOCK / 2,
        (pane["bottom"] - pane["top"]) / pane["window"] >= 0.65,
        last <= dock,
        errors,
    ) == (True, True, True, [])


#: The hub on an iPhone 13 today, measured on dev: its 45 px header, and an app
#: header wrapped to three rows (125 px against the reader's own 52 px one).
HUB_TODAY = 45 + (125 - 52)


def test_with_the_hubs_three_row_header_the_paper_still_takes_two_thirds(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, 664) as page:
        page.evaluate(HOST, [HUB_TODAY, DOCK])
        page.wait_for_timeout(1_500)
        # Act
        pane = page.evaluate(MEASURE)
        _shot(page, "phone-paper-hub-three-row-header")
        scrolls = page.evaluate(
            "document.scrollingElement.scrollHeight > innerHeight + 1"
        )
        errors = page.lp_errors
    # Assert: at least 65% of the screen, and the page itself does not scroll.
    assert (
        round((pane["bottom"] - pane["top"]) / pane["window"], 3) >= 0.65,
        scrolls,
        errors,
    ) == (True, False, [])


def test_a_desktop_keeps_the_readers_side_margins_and_gives_the_paper_the_height(
    evidence_host, mounted_browser
):
    # Arrange
    with _reader(mounted_browser, 1_440, 900) as page:
        # Act
        padding = page.evaluate(
            """() => { const s = getComputedStyle(document.querySelector('#live-paper-root'));
              return [parseFloat(s.paddingLeft), parseFloat(s.paddingRight),
                      parseFloat(s.paddingTop) + parseFloat(s.paddingBottom)]; }"""
        )
    # Assert: side margins stay; above and below, thin edges (the height is the paper's).
    assert (min(padding[:2]) >= 12, padding[2] <= 12) == (True, True)


def test_a_phone_turned_sideways_fits_the_page_to_the_width(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 844, 390) as page:
        page.wait_for_timeout(1_200)
        # Act
        pane = page.evaluate(MEASURE)
        _shot(page, "phone-landscape-fit-width")
        errors = page.lp_errors
    # Assert: the page fills the pane's width, not a stamp the pane's height tall.
    assert (pane["page"] >= 0.85 * pane["width"], errors) == (True, [])
