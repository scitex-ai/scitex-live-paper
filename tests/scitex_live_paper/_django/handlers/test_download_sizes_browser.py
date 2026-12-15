"""The download button and menu show each download's size, in Chromium (no mocks).

A real mounted Django server and the real reader: the button shows the PDF's
size; opening the menu sizes the one-file HTML and the evidence bundle (exact,
the bytes then served) and shows the highlighted-PDF exports as "≈" the PDF's
size; every size reads like "1.2 MB"; the paper's right-click menu keeps its
plain labels.
"""

from __future__ import annotations

import re

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper

SIZE = re.compile(r"^(≈ )?\d+(\.\d)? (B|KB|MB|GB)$")
LABELS = """() => Object.fromEntries([...document.querySelectorAll('.lp-pdf-download [data-size-for]')]
  .filter((e) => !e.hidden).map((e) => [e.dataset.sizeFor + ':' + (e.closest('a, button').dataset.pdfExport || ''), e.textContent]))"""


def test_the_button_and_the_menu_show_each_downloads_size(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_function(
            "!document.querySelector('[data-size-for=\"pdf\"]').hidden"
        )
        button = page.locator(
            '#live-paper-download-pdf [data-size-for="pdf"]'
        ).inner_text()
        # Act: open the menu; the generated downloads get their sizes.
        page.locator(".lp-pdf-variants > summary").click()
        page.wait_for_function(
            """() => [...document.querySelectorAll('[data-size-for="html"], [data-size-for="zip"]')]
              .every((e) => !e.hidden && e.textContent !== 'calculating…')""",
            timeout=60_000,
        )
        _shot(page, "download-menu-sizes-1280x800")
        labels = page.evaluate(LABELS)
        menu_entries = page.evaluate(
            """() => [...document.querySelectorAll('.lp-pdf-variants-menu .lp-download-label')]
              .map((e) => e.textContent)"""
        )
        errors = page.lp_errors
    # Assert: human-readable sizes; the exports approximate, the rest exact.
    assert (
        bool(SIZE.match(button)) and not button.startswith("≈"),
        sorted(labels),
        all(SIZE.match(text) for text in labels.values()),
        [k for k, text in labels.items() if text.startswith("≈")],
        menu_entries[:2],
        errors,
    ) == (
        True,
        ["html:", "pdf:", "pdf_exports:graph", "pdf_exports:highlights", "zip:"],
        True,
        ["pdf_exports:highlights", "pdf_exports:graph"],
        ["HTML with claims (offline, one file)", "Evidence bundle (.zip)"],
        [],
    ), labels
