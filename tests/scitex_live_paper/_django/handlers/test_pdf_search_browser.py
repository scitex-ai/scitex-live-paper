"""Search inside the PDF, in Chromium (no mocks).

WHY THIS FILE EXISTS. The browser's Ctrl+F searched the page around the
paper, not the paper; the operator asked for a search inside the PDF on
Ctrl+K (and Ctrl+F in the paper). A real mounted Django server and the real
reader over a real 12-page PDF whose lines read "Line N of page P: ...".
Checks: Ctrl+K opens the box; a query counts its matches across pages and
scrolls to the first, highlighted on its page; Enter steps to the next;
Esc closes the box and clears the highlights.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper


def test_ctrl_k_searches_inside_the_paper(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_selector("#live-paper-pdf > *")
        page.wait_for_timeout(800)
        # Act
        page.keyboard.press("Control+k")
        opened = page.is_visible(".lp-pdf-search")
        page.fill(".lp-pdf-search input", "of page 7")
        page.wait_for_function(
            "document.querySelector('.lp-pdf-search-count').textContent.includes('/')",
            timeout=20_000,
        )
        page.wait_for_selector(".lp-pdf-search-current", timeout=20_000)
        first = page.inner_text(".lp-pdf-search-count")
        on_page = page.evaluate(
            """() => {
              const hit = document.querySelector('.lp-pdf-search-current');
              const slots = [...document.querySelectorAll('#live-paper-pdf > *')];
              return slots.findIndex((s) => s.contains(hit)) + 1;
            }"""
        )
        _shot(page, "pdf-search-match")
        page.press(".lp-pdf-search input", "Enter")
        second = page.inner_text(".lp-pdf-search-count")
        page.press(".lp-pdf-search input", "Escape")
        closed = page.is_hidden(".lp-pdf-search")
        leftover = page.locator(".lp-pdf-search-hit").count()
        errors = page.lp_errors
    # Assert
    total = first.split("/")[1].strip()
    assert (
        opened,
        first.startswith("1 /") and int(total) > 1,
        on_page,
        second == f"2 / {total}",
        closed,
        leftover,
        errors,
    ) == (True, True, 7, True, True, 0, [])
