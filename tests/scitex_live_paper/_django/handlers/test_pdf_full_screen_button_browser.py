"""The phone's one-tap full screen (pdf-full-screen-button.js), in Chromium (no mocks).

A real mounted Django server and the real reader, on phone viewports -- an
iPhone 13 and a short in-app browser (Gmail's, about 580 px tall) -- with a
host page around it: a header above the app and a dock floating over the
bottom, as the hub draws them. One tap on the paper's full-screen button gives
the paper at least 90% of the screen, above the host's header and dock; a
second tap (or Back) returns to the reader. Desktop has no such button.
"""

from __future__ import annotations

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_enlarge_browser import ENLARGED, _twelve_page_paper
from .test_pdf_phone_layout_browser import DOCK, HOST, HOST_HEADER, _phone
from .test_pdf_reader_pages_browser import _reader, _shot

BUTTON = ".lp-full-screen-button"

#: Share of the screen that shows the paper: a 9-column grid of points, every
#: 4 px down, whose topmost element is inside the paper's scroll box.
SHARE = """() => {
  const pane = document.querySelector('.lp-reader-document');
  let hit = 0, n = 0;
  for (let y = 2; y < innerHeight; y += 4) {
    for (let i = 0; i < 9; i++) {
      const el = document.elementFromPoint(Math.round((i + 0.5) * innerWidth / 9), y);
      hit += !!el && pane.contains(el); n++;
    }
  }
  return hit / n;
}"""


@pytest.mark.parametrize("height", [664, 580], ids=["iphone13", "inapp580"])
def test_one_tap_gives_the_paper_nine_tenths_of_a_phone_screen(
    evidence_host, mounted_browser, height
):
    # Arrange: the reader inside a host page with a header and a floating dock.
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, height) as page:
        page.evaluate(HOST, [HOST_HEADER, DOCK])
        page.wait_for_timeout(1_500)
        before = page.evaluate(SHARE)
        _shot(page, f"phone-full-screen-before-{height}")
        # Act
        page.locator(BUTTON).tap()
        page.wait_for_timeout(1_000)
        after = page.evaluate(SHARE)
        enlarged = page.evaluate(ENLARGED)
        label = page.locator(BUTTON).get_attribute("aria-label")
        _shot(page, f"phone-full-screen-after-{height}")
        errors = page.lp_errors
    # Assert: the paper fills at least 90% of the screen, header and dock gone.
    seen = {"enlarged": enlarged, "share_at_least_90": after >= 0.90,
            "label": label, "errors": errors}
    assert seen == {"enlarged": True, "share_at_least_90": True,
                    "label": "Leave full screen", "errors": []}, (before, after)


def test_a_second_tap_returns_to_the_reader_and_leaves_the_browser_full_screen(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, 664) as page:
        page.evaluate(HOST, [HOST_HEADER, DOCK])
        page.wait_for_timeout(1_500)
        page.locator(BUTTON).tap()
        page.wait_for_timeout(1_000)
        browser_full = page.evaluate(
            "() => !document.fullscreenEnabled || document.fullscreenElement === document.documentElement"
        )
        # Act
        page.locator(BUTTON).tap()
        page.wait_for_timeout(1_000)
        enlarged = page.evaluate(ENLARGED)
        still_full = page.evaluate("() => Boolean(document.fullscreenElement)")
        label = page.locator(BUTTON).get_attribute("aria-label")
        errors = page.lp_errors
    # Assert: where the browser allows it, the first tap also hid its own bars.
    seen = {"browser_full": browser_full, "enlarged": enlarged,
            "still_full": still_full, "label": label, "errors": errors}
    assert seen == {"browser_full": True, "enlarged": False,
                    "still_full": False, "label": "Full screen", "errors": []}


def test_back_leaves_the_full_screen_a_tap_opened(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _phone(mounted_browser, 390, 580) as page:
        page.wait_for_timeout(1_500)
        page.locator(BUTTON).tap()
        page.wait_for_timeout(800)
        # Act
        page.go_back()
        page.wait_for_timeout(1_000)
        enlarged = page.evaluate(ENLARGED)
        label = page.locator(BUTTON).get_attribute("aria-label")
    # Assert
    assert (enlarged, label) == (False, "Full screen")


def test_the_desktop_reader_has_no_full_screen_button(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(1_000)
        # Act
        shown = page.locator(BUTTON).is_visible()
    # Assert: desktop stays as it is (F and the right-click menu).
    assert not shown
