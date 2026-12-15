"""The reader's download button, in Chromium (no mocks).

A real mounted Django server and the real reader: the button downloads the
paper PDF; its menu offers the one-file reader (HTML with claims) and the
evidence bundle (.zip), each a real download named after the paper.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper


def test_the_download_button_and_its_menu_download_pdf_html_and_zip(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_timeout(500)
        # Act: the button, then the menu's two entries.
        with page.expect_download() as pdf:
            page.locator("#live-paper-download-pdf").click()
        page.locator(".lp-pdf-variants > summary").click()
        _shot(page, "download-menu-1280x800")
        labels = page.locator(
            ".lp-pdf-variants-menu > :is(a, button):visible .lp-download-label"
        ).all_inner_texts()
        with page.expect_download() as html:
            page.get_by_text("HTML with claims (offline, one file)").click()
        page.locator(".lp-pdf-variants > summary").click()
        with page.expect_download() as zip_file:
            page.get_by_text("Evidence bundle (.zip)").click()
        names = [d.value.suggested_filename for d in (pdf, html, zip_file)]
        errors = page.lp_errors
    # Assert
    assert (
        labels[:2],
        [name.rsplit(".", 1)[-1] for name in names],
        all(name.startswith("alice_") and "_wip." in name for name in names),
        errors,
    ) == (
        ["HTML with claims (offline, one file)", "Evidence bundle (.zip)"],
        ["pdf", "html", "zip"],
        True,
        [],
    ), names
