"""What the server says when something cannot be shown, in the reader's language (no mocks)."""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper


def _message_without_a_graph(host, mounted, language):
    _twelve_page_paper(host)
    for claim in host.reports["alice"]["claims"]:
        claim.pop("graph", None)
    with _reader(mounted, 1440, 900) as page:
        page.evaluate("lang => { document.getElementById('live-paper-root').lang = lang; }", language)
        page.locator("#live-paper-pdf .lp-rich-overlay").first.click()
        message = page.locator("#live-paper-claims .lp-claim-dag-empty")
        message.wait_for()
        _shot(page, f"no-graph-{language}")
        return message.inner_text()


def test_a_japanese_reader_is_told_in_japanese_that_there_is_no_graph(evidence_host, mounted_browser):
    # Arrange
    expected = "この数値には根拠の経路がありません。"
    # Act
    shown = _message_without_a_graph(evidence_host, mounted_browser, "ja")
    # Assert
    assert shown == expected


def test_an_english_reader_is_told_in_english_that_there_is_no_graph(evidence_host, mounted_browser):
    # Arrange
    expected = "No evidence graph for this claim."
    # Act
    shown = _message_without_a_graph(evidence_host, mounted_browser, "en")
    # Assert
    assert shown == expected


# EOF
