"""The enlarged PDF view, in Chromium (no mocks).

A real mounted Django server and the real reader over a real 12-page PDF: the
toolbar's enlarge button makes the paper fill the viewport on the page it was
showing; the zoom controls and Ctrl + wheel zoom it; its claim marks stay
clickable; Esc, the close button and (on a phone) the browser's Back button
return to the reader on the same page.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import (
    PAGE_AT_TOP,
    _reader,
    _shot,
    _twelve_page_paper,
)

ENLARGED = (
    "document.querySelector('#live-paper-root').hasAttribute('data-pdf-enlarged')"
)


def _scroll_to_page(page, number):
    page.evaluate(
        """(n) => { const s = document.querySelector('.lp-reader-document');
        const slot = document.querySelectorAll('#live-paper-pdf > *')[n - 1];
        s.scrollTop += slot.getBoundingClientRect().top - s.getBoundingClientRect().top; }""",
        number,
    )
    page.wait_for_timeout(500)


def _paper_box(page):
    return page.locator(".lp-reader-document").bounding_box()


def _scale(page):
    return page.evaluate(
        "() => document.querySelector('#live-paper-pdf > *').getBoundingClientRect().width"
    )


def test_esc_leaves_the_enlarged_view_on_the_same_page(evidence_host, mounted_browser):
    # Arrange: reading page 6 in the normal reader.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        _scroll_to_page(page, 6)
        before_box = _paper_box(page)
        before_page = page.evaluate(PAGE_AT_TOP)
        enlarge = page.get_by_role("button", name="Enlarge PDF")
        # Act: enlarge, then press Esc.
        enlarge.click()
        page.wait_for_timeout(800)
        enlarged = page.evaluate(ENLARGED)
        enlarged_box = _paper_box(page)
        enlarged_page = page.evaluate(PAGE_AT_TOP)
        zoom_visible = page.get_by_role("group", name="PDF zoom").is_visible()
        rail_visible = page.locator("#live-paper-navigation").is_visible()
        _shot(page, "pdf-enlarged-desktop")
        page.keyboard.press("Escape")
        page.wait_for_timeout(800)
        after = page.evaluate(ENLARGED)
        after_page = page.evaluate(PAGE_AT_TOP)
        after_box = _paper_box(page)
        errors = page.lp_errors
    # Assert: the paper filled the window (no rail) on page 6, and came back.
    assert (
        before_page,
        enlarged,
        enlarged_box["width"] >= 1280 - 40 > before_box["width"],
        enlarged_box["height"] > before_box["height"],
        zoom_visible,
        rail_visible,
        enlarged_page,
        after,
        after_page,
        abs(after_box["width"] - before_box["width"]) < 2,
        errors,
    ) == (6, True, True, True, True, False, 6, False, 6, True, [])


def test_zoom_controls_and_ctrl_wheel_zoom_the_enlarged_paper(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        page.get_by_role("button", name="Enlarge PDF").click()
        page.wait_for_timeout(800)
        fit = _scale(page)
        # Act: zoom in with the control, then out with Ctrl + wheel, then fit.
        page.get_by_role("button", name="Zoom in").click()
        page.wait_for_timeout(600)
        zoomed_in = _scale(page)
        box = _paper_box(page)
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 200)
        page.keyboard.down("Control")
        page.mouse.wheel(0, 120)
        page.keyboard.up("Control")
        page.wait_for_timeout(600)
        wheeled_out = _scale(page)
        page.get_by_role("button", name="Zoom in").click()
        page.wait_for_timeout(600)
        page.get_by_role("button", name="Fit width").click()
        page.wait_for_timeout(600)
        refit = _scale(page)
        # Leaving resets the zoom chosen in the enlarged view.
        page.get_by_role("button", name="Zoom in").click()
        page.wait_for_timeout(600)
        page.get_by_role("button", name="Close enlarged view").click()
        page.wait_for_timeout(800)
        pane_width = _paper_box(page)["width"]
        left_scale = _scale(page)
        errors = page.lp_errors
    # Assert
    assert (
        zoomed_in > fit * 1.1,
        wheeled_out < zoomed_in * 0.95,
        abs(refit - fit) < 2,
        left_scale <= pane_width,
        errors,
    ) == (True, True, True, True, [])


def test_claim_marks_stay_clickable_in_the_enlarged_view(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        page.get_by_role("button", name="Enlarge PDF").click()
        page.wait_for_timeout(800)
        pane_hidden = not page.locator("#live-paper-claims").is_visible()
        # Act: click the claim's mark on page 1.
        page.locator("#live-paper-pdf .lp-rich-overlay").first.click()
        page.wait_for_selector("#live-paper-claims .lp-claim-detail")
        page.wait_for_timeout(300)
        pane_shown = page.locator("#live-paper-claims").is_visible()
        still_enlarged = page.evaluate(ENLARGED)
        _shot(page, "pdf-enlarged-desktop-claim")
        # Esc first closes the claim, then leaves the enlarged view.
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        after_first = page.evaluate(ENLARGED)
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        after_second = page.evaluate(ENLARGED)
        errors = page.lp_errors
    # Assert
    assert (
        pane_hidden,
        pane_shown,
        still_enlarged,
        after_first,
        after_second,
        errors,
    ) == (
        True,
        True,
        True,
        True,
        False,
        [],
    )


def test_phone_enlarged_view_fills_the_screen_and_back_returns(
    evidence_host, mounted_browser
):
    # Arrange: an iPhone-sized touch screen, reading page 4.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844, is_mobile=True, has_touch=True) as page:
        page.wait_for_timeout(800)
        _scroll_to_page(page, 4)
        url = page.url
        # Act: enlarge with a tap, then the browser's Back button.
        page.get_by_role("button", name="Enlarge PDF").tap()
        page.wait_for_timeout(800)
        root = page.locator("#live-paper-root").bounding_box()
        paper = _paper_box(page)
        first_page = _scale(page)
        close = page.get_by_role("button", name="Close enlarged view")
        close_box = close.bounding_box()
        enlarged_page = page.evaluate(PAGE_AT_TOP)
        no_overflow = page.evaluate(
            "() => document.documentElement.scrollWidth <= window.innerWidth"
        )
        _shot(page, "pdf-enlarged-phone")
        entries = page.evaluate("history.length")
        page.go_back()
        page.wait_for_timeout(800)
        after = page.evaluate(ENLARGED)
        after_page = page.evaluate(PAGE_AT_TOP)
        same_url = page.url == url
        # The close button also leaves it, and leaves no history entry behind.
        page.get_by_role("button", name="Enlarge PDF").tap()
        page.wait_for_timeout(500)
        page.get_by_role("button", name="Close enlarged view").tap()
        page.wait_for_timeout(500)
        closed = not page.evaluate(ENLARGED)
        history_grew = page.evaluate("history.length") > entries
        errors = page.lp_errors
    # Assert: the reader covered the screen, the page fit its width, the close
    # button is a usable touch target, and Back returned to page 4.
    assert (
        (root["x"], root["y"], root["width"], root["height"]),
        paper["width"] >= 390 - 24,
        first_page <= paper["width"],
        close_box["width"] >= 32 and close_box["height"] >= 32,
        enlarged_page,
        no_overflow,
        after,
        after_page,
        same_url,
        closed,
        history_grew,
        errors,
    ) == ((0, 0, 390, 844), True, True, True, 4, True, False, 4, True, True, False, [])
