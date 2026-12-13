"""Only a stated stage marks the pages (viewer.js), in Chromium (no mocks).

A real mounted Django server and the real reader over a real PDF whose bundle
states no stage (no ``state.yaml``): its stage is the loader's default, which
the reader never shows, so the pages carry no "Preprint" mark.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_enlarge_browser import _twelve_page_paper
from .test_pdf_reader_pages_browser import _reader

MARK = """() => getComputedStyle(document.querySelector('.stx-pdf-page'), '::after').content"""


def test_a_bundle_that_states_no_stage_has_no_page_mark(evidence_host, mounted_browser):
    # Arrange: a bundle without state.yaml.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.locator(".stx-pdf-page").first.wait_for()
        page.wait_for_timeout(800)
        # Act
        mark = page.evaluate(MARK)
    # Assert
    assert mark in ("none", "normal", "")
