"""The enlarged PDF view, in Chromium (no mocks).

A real mounted Django server and the real reader over a real 12-page PDF: the
reader opens on whole pages; F or the PDF's context menu makes the paper fill
the viewport on the page it was showing (no buttons); Ctrl + / - / 0 and Ctrl
+ wheel zoom it; its claim marks stay clickable; Esc, the menu and the
browser's Back button return to the reader on the same page.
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


def _full_screen(page):
    """F with the paper focused opens (or leaves) the full-screen view."""
    page.locator(".lp-reader-document").focus()
    page.keyboard.press("f")
    page.wait_for_timeout(800)


def _menu(page, name):
    """Choose *name* in the PDF's context menu (a right-click, or a long press).

    The right-click is a single synthetic event: if it lands while the reader
    is still entering or leaving full screen (slow under a loaded machine), no
    menu opens. Ask again -- as a person would -- until the entry shows.
    """
    item = page.get_by_role("menuitem", name=name)
    for _ in range(20):
        box = _paper_box(page)
        page.evaluate(
            """([x, y]) => document.elementFromPoint(x, y).dispatchEvent(new MouseEvent(
              'contextmenu', { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 2 }))""",
            [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2],
        )
        page.wait_for_timeout(250)
        if item.is_visible():
            break
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
    item.click()
    page.wait_for_timeout(800)


def _paper_box(page):
    return page.locator(".lp-reader-document").bounding_box()


def _scale(page):
    return page.evaluate(
        "() => document.querySelector('#live-paper-pdf > *').getBoundingClientRect().width"
    )


#: Does one whole page fit in the reader's visible scroll box?
WHOLE_PAGE_FITS = """() => {
  const scroller = document.querySelector('.lp-reader-document');
  const slot = document.querySelector('#live-paper-pdf > *');
  return slot.getBoundingClientRect().height <= scroller.clientHeight;
}"""


def test_the_reader_opens_on_whole_pages_in_both_views(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        # Act: the normal reader, then the enlarged view.
        normal = page.evaluate(WHOLE_PAGE_FITS)
        _shot(page, "pdf-fit-page-desktop")
        _full_screen(page)
        enlarged = page.evaluate(WHOLE_PAGE_FITS)
        zoom_buttons = page.locator(
            ".lp-pdf-enlarge, [data-pdf-zoom], .lp-pdf-zoom, .lp-graph-controls button"
        ).count()
        _shot(page, "pdf-enlarged-desktop")
        errors = page.lp_errors
    # Assert: a whole page is in view each time; no zoom buttons.
    assert (normal, enlarged, zoom_buttons, errors) == (True, True, 0, [])


def test_esc_leaves_the_enlarged_view_on_the_same_page(evidence_host, mounted_browser):
    # Arrange: reading page 6 in the normal reader.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        _scroll_to_page(page, 6)
        before_box = _paper_box(page)
        before_page = page.evaluate(PAGE_AT_TOP)
        # Act: F opens the full-screen view, then press Esc.
        _full_screen(page)
        enlarged = page.evaluate(ENLARGED)
        enlarged_box = _paper_box(page)
        enlarged_page = page.evaluate(PAGE_AT_TOP)
        rail_visible = page.locator("#live-paper-navigation").is_visible()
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
        rail_visible,
        enlarged_page,
        after,
        after_page,
        abs(after_box["width"] - before_box["width"]) < 2,
        errors,
    ) == (6, True, True, True, False, 6, False, 6, True, [])


def test_ctrl_keys_and_ctrl_wheel_zoom_the_paper_in_both_views(
    evidence_host, mounted_browser
):
    # Arrange: the normal reader with the paper focused.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        page.locator(".lp-reader-document").focus()
        fit = _scale(page)
        zoom_before = page.evaluate("window.devicePixelRatio")
        # Act: Ctrl + = zooms the paper (not the page); Ctrl + 0 fits a page again.
        page.keyboard.press("Control+Equal")
        page.wait_for_timeout(600)
        normal_in = _scale(page)
        page.keyboard.press("Control+Digit0")
        page.wait_for_timeout(600)
        normal_reset = _scale(page)
        # The enlarged view: the toolbar has focus, Ctrl + - still zooms the paper.
        _full_screen(page)
        enlarged_fit = _scale(page)
        page.locator("#live-paper-download-pdf").focus()
        page.keyboard.press("Control+Minus")
        page.wait_for_timeout(600)
        enlarged_out = _scale(page)
        box = _paper_box(page)
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 200)
        page.keyboard.down("Control")
        page.mouse.wheel(0, -120)
        page.keyboard.up("Control")
        page.wait_for_timeout(600)
        wheeled_in = _scale(page)
        page.keyboard.press("Meta+Digit0")
        page.wait_for_timeout(600)
        enlarged_reset = _scale(page)
        # Leaving resets a zoom chosen in the enlarged view.
        page.keyboard.press("Control+Equal")
        page.wait_for_timeout(600)
        page.keyboard.press("Escape")
        page.wait_for_timeout(800)
        left = page.evaluate(WHOLE_PAGE_FITS)
        zoom_after = page.evaluate("window.devicePixelRatio")
        errors = page.lp_errors
    # Assert
    assert (
        normal_in > fit * 1.1,
        abs(normal_reset - fit) < 2,
        enlarged_out < enlarged_fit * 0.95,
        wheeled_in > enlarged_out * 1.05,
        abs(enlarged_reset - enlarged_fit) < 2,
        left,
        zoom_after == zoom_before,
        errors,
    ) == (True, True, True, True, True, True, True, [])


def test_claim_marks_stay_clickable_in_the_enlarged_view(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        _full_screen(page)
        pane_hidden = not page.locator("#live-paper-claims").is_visible()
        # Act: click the claim's mark on page 1.
        page.locator("#live-paper-pdf .lp-rich-overlay").first.click()
        page.wait_for_selector("#live-paper-claims .lp-claim-detail")
        page.wait_for_timeout(300)
        pane_shown = page.locator("#live-paper-claims").is_visible()
        still_enlarged = page.evaluate(ENLARGED)
        _shot(page, "pdf-enlarged-desktop-claim")
        # Esc first closes the claim, then leaves the enlarged view. (The
        # pointer leaves the mark first: resting on it previews the claim.)
        page.mouse.move(1270, 790)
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
        whole_page = page.evaluate(WHOLE_PAGE_FITS)
        _shot(page, "pdf-fit-page-phone")
        _scroll_to_page(page, 4)
        url = page.url
        # Act: full screen from the long-press menu, then the browser's Back button.
        _menu(page, "Full screen")
        root = page.locator("#live-paper-root").bounding_box()
        paper = _paper_box(page)
        first_page = _scale(page)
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
        # The menu also leaves it, and leaves no history entry behind.
        _menu(page, "Full screen")
        _menu(page, "Exit full screen")
        closed = not page.evaluate(ENLARGED)
        history_grew = page.evaluate("history.length") > entries
        errors = page.lp_errors
    # Assert: the reader covered the screen, the page fit its width, and Back
    # returned to page 4.
    assert (
        (root["x"], root["y"], root["width"], root["height"]),
        paper["width"] >= 390 - 24,
        first_page <= paper["width"],
        enlarged_page,
        no_overflow,
        after,
        after_page,
        same_url,
        closed,
        history_grew,
        whole_page,
        errors,
    ) == (
        (0, 0, 390, 844),
        True,
        True,
        4,
        True,
        False,
        4,
        True,
        True,
        False,
        True,
        [],
    )


def _menu_labels(page):
    """The PDF context menu's entries: (label, shortcut text)."""
    page.evaluate(
        """() => { const pdf = document.querySelector('.lp-reader-document');
          const b = pdf.getBoundingClientRect();
          const x = b.left + b.width / 2, y = b.top + Math.min(b.height / 2, 200);
          document.elementFromPoint(x, y).dispatchEvent(new MouseEvent('contextmenu',
            { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 2 })); }"""
    )
    page.get_by_role("menuitem").first.wait_for()
    labels = page.get_by_role("menuitem").all_inner_texts()
    page.keyboard.press("Escape")
    return [" ".join(label.split()) for label in labels]


def test_every_reader_action_is_in_the_menu_and_the_toolbar_shows_only_the_download_button(
    evidence_host, mounted_browser
):
    # Arrange
    with _reader(mounted_browser, 1_440, 900) as page:
        page.wait_for_timeout(500)
        # Act
        labels = _menu_labels(page)
        buttons = page.locator(".lp-reader-actions .stx-button:visible").evaluate_all(
            "els => els.map((e) => e.closest('.lp-pdf-download') ? 'download' : e.className)"
        )
        errors = page.lp_errors
    # Assert: each action is listed, with its key where it has one; the
    # toolbar shows only the download button (and its menu) on a desktop.
    wanted = [
        "Full screen F",
        "Open in new window Shift + F",
        "Zoom in Ctrl + +",
        "Zoom out Ctrl + −",
        "Fit page Ctrl + 0",
        "Fit width W",
        "Download PDF",
        "Copy link",
    ]
    assert (
        [w for w in wanted if not any(label.startswith(w) for label in labels)],
        [label for label in labels if not label.strip()],
        buttons,
        errors,
    ) == ([], [], ["download", "download"], [])


def test_the_paper_opens_in_a_new_window_full_screen_with_its_marks(
    evidence_host, mounted_browser
):
    # Arrange: a paper with a claim marked on its first page.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        base = page.url
        # Act: what "Open in new window" (and Shift + F) opens.
        page.goto(base + ("&" if "?" in base else "?") + "lp_view=full")
        page.wait_for_selector("#live-paper-pdf .stx-pdf-page canvas")
        page.wait_for_function(ENLARGED)
        page.locator("#live-paper-pdf [data-overlay-id]").first.wait_for()
        _shot(page, "pdf-open-in-new-window")
        marks = page.locator("#live-paper-pdf [data-overlay-id]").count()
        page.keyboard.press("Escape")
        page.wait_for_function("!(" + ENLARGED + ")")
        errors = page.lp_errors
    # Assert: the reader, full screen with its claim marks; Esc returns.
    assert (marks > 0, errors) == (True, [])


def test_w_fits_the_width_and_ctrl_0_fits_the_page_again(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        page.wait_for_timeout(500)
        width = lambda: page.locator("#live-paper-pdf > :first-child").bounding_box()[
            "width"
        ]
        fit_page = width()
        pane = lambda: page.locator(".lp-reader-document").bounding_box()["width"]
        # Act: nothing has focus and the pointer is off the paper; the keys
        # still go to the paper.
        page.evaluate("document.activeElement?.blur()")
        page.keyboard.press("w")
        page.wait_for_timeout(800)
        fit_width, wide_pane = width(), pane()
        _shot(page, "pdf-fit-width")
        page.set_viewport_size({"width": 1_100, "height": 900})
        page.wait_for_timeout(1_200)
        narrower, narrow_pane = width(), pane()
        page.set_viewport_size({"width": 1_440, "height": 900})
        page.wait_for_timeout(1_200)
        page.keyboard.press("Control+0")
        page.wait_for_timeout(800)
        back = width()
        errors = page.lp_errors
    # Assert: W fills the pane's width and keeps filling it as the pane
    # narrows; Ctrl + 0 returns to the whole page.
    assert (
        fit_width > fit_page * 1.1,
        fit_width >= 0.85 * wide_pane,
        narrower < fit_width and narrower >= 0.85 * narrow_pane,
        abs(back - fit_page) <= 2,
        errors,
    ) == (True, True, True, True, [])


_OPEN_VALUE_LINES = (
    ("Accuracy on held trials reached", "Recall in the first cohort was"),
    ("Sensitivity after tuning climbed to", "Specificity for late seizures fell to"),
    ("Mean latency across sessions was", "The pooled effect size came to"),
)


def _paper_with_open_values(host):
    """Three pages of results whose values no claim marks: coverage findings."""
    import pymupdf

    pdf = pymupdf.open()
    for number in range(3):
        page = pdf.new_page(width=595, height=842)
        page.insert_text(
            (72, 90), f"{number + 1}. Results", fontname="hebo", fontsize=12
        )
        # Distinct wording on every page: lines repeated across pages are
        # running headers to the scan, never findings.
        for row, words in enumerate(_OPEN_VALUE_LINES[number]):
            page.insert_text(
                (72, 140 + 90 * row),
                f"{words} {41.5 + 7 * row + number:.1f} overall.",
                fontname="helv",
                fontsize=11,
            )
    root = host.roots["alice"]
    (root / "manuscript.pdf").write_bytes(pdf.tobytes())
    pdf.close()
    for stale in ("pdf-anchors.json", "manuscript.pdf-anchors.json"):
        (root / stale).unlink(missing_ok=True)


def _coverage(page):
    status = page.locator("#lp-all-claims-panel #live-paper-coverage")
    page.wait_for_function(
        "/Coverage check/.test(document.querySelector('#live-paper-coverage')?.textContent || '')"
    )
    return status


def test_the_coverage_check_sits_in_the_claims_pane_and_locates_its_findings(
    evidence_host, mounted_browser
):
    # Arrange: three pages whose result values no claim marks.
    _paper_with_open_values(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        status = _coverage(page)
        above_paper = page.locator(".lp-reader-document #live-paper-coverage").count()
        findings = status.locator(".lp-coverage-findings button")
        # Act: open the list and choose the last finding.
        status.locator("summary").click()
        findings.last.click()
        page.wait_for_timeout(800)
        _shot(page, "coverage-in-claims-pane")
        in_view = page.evaluate(
            """() => { const s = document.querySelector('.lp-reader-document').getBoundingClientRect();
              return [...document.querySelectorAll('.lp-coverage-mark')].some((m) => {
                const r = m.getBoundingClientRect(); return r.top >= s.top && r.bottom <= s.bottom; }); }"""
        )
        count = findings.count()
        errors = page.lp_errors
    # Assert: the line is in the claims pane, not above the paper; a chosen
    # finding's dashed mark is in view.
    assert (above_paper, count > 0, in_view, errors) == (0, True, True, [])


def test_on_a_phone_a_chosen_finding_closes_the_pane_and_shows_its_mark(
    evidence_host, mounted_browser
):
    # Arrange
    _paper_with_open_values(evidence_host)
    with _reader(mounted_browser, 390, 844, is_mobile=True, has_touch=True) as page:
        page.get_by_role("button", name="Claim evidence", exact=True).click()
        status = _coverage(page)
        status.locator("summary").click()
        _shot(page, "coverage-in-claims-pane-iphone13")
        # Act
        status.locator(".lp-coverage-findings button").last.click()
        page.wait_for_timeout(800)
        _shot(page, "coverage-located-iphone13")
        drawer_open = page.locator("#live-paper-claims").is_visible()
        in_view = page.evaluate(
            """() => [...document.querySelectorAll('.lp-coverage-mark')].some((m) => {
                const r = m.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })"""
        )
        errors = page.lp_errors
    # Assert
    assert (drawer_open, in_view, errors) == (False, True, [])
