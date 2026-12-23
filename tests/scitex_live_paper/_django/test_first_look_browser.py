"""What a first-time visitor meets in the reader, in Chromium (no mocks).

A number is clicked: the evidence pane says where it comes from and nothing
covers the text around it, on a computer or a phone. A Japanese visitor meets
no English word of the reader's own, also in the parts Rich PDF draws (page
list, comments) and the ones that open later (menus, the HTML view).
"""

from __future__ import annotations

import pytest

from .handlers.test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .handlers.test_evidence_pages_browser import _open_pdf_menu, mounted_browser  # noqa: F401
from .handlers.test_pdf_reader_pages_browser import _reader, _shot
from .handlers.test_pdf_supports_browser import _sentence, _sentence_paper

DESKTOP = {"width": 1_440, "height": 900}
PHONE = {"width": 390, "height": 664, "is_mobile": True, "has_touch": True}

#: The hint's box against the pane's and the sentence's lines.
HINT = """() => {
  const tip = document.querySelector('.lp-support-tip');
  const box = tip.getBoundingClientRect();
  const pane = document.querySelector('.lp-reader-document').getBoundingClientRect();
  const marks = [...document.querySelectorAll('.lp-rich-overlay[data-overlay-id="conclusion"]')]
    .map((mark) => mark.getBoundingClientRect());
  return {
    shown: box.width > 0 && box.height > 0,
    whole: box.left >= pane.left && box.right <= pane.right && tip.scrollWidth <= tip.clientWidth,
    covers: marks.some((m) => m.top < box.bottom && m.bottom > box.top),
    text: tip.textContent,
  };
}"""

#: Every text and label of the reader without a Japanese letter. Left out: what
#: the paper, its files and its registry say in their own words.
ENGLISH = r"""() => {
  const theirs = ['.stx-pdf-page', 'code', 'q', 'option', '.lp-chain-name', '.lp-claim-checks', '.rpdf-nav-bookmarks',
    '.rpdf-discussion-list', '.lp-claim-value', '.lp-claim-id', '.lp-claim-detail-value', '.lp-claim-detail-description',
    '.lp-hash-display', '.lp-download-size', '.lp-format-tabs [role=tab]', '.lp-graph-node', '.lp-source-preview',
    '.lp-chain-row', '.lp-claim-id-button', '.lp-graph-figure', '.lp-claim-dag-svg', '.lp-claim > button',
    '.lp-stage-notice', '.lp-claim-detail-label', '.lp-evidence-reason'].join(', ');
  const plain = (text) => /[A-Za-z]{3}/.test(text) && !/^claim_[0-9a-f]+$/.test(text) && !/[぀-ヿ一-鿿]/.test(text);
  const seen = (node) => node.getClientRects().length > 0;
  const found = new Set();
  const root = document.getElementById('live-paper-root');
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node; (node = walk.nextNode());) {
    const text = node.data.trim();
    if (plain(text) && seen(node.parentElement) && !node.parentElement.closest(theirs)) found.add(text);
  }
  for (const node of root.querySelectorAll('[title], [aria-label], [placeholder]')) {
    if (!seen(node) || node.closest(theirs)) continue;
    for (const name of ['title', 'aria-label', 'placeholder']) {
      const text = node.getAttribute(name);
      if (text && plain(text)) found.add(name + ': ' + text);
    }
  }
  return [...found];
}"""


@pytest.mark.parametrize("device", [DESKTOP, PHONE], ids=["computer", "phone"])
def test_a_chosen_sentence_has_no_hint_over_the_text(
    evidence_host, mounted_browser, device
):  # noqa: F811
    # Arrange
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, **device) as page:
        sentence = _sentence(page)
        # Act
        sentence.tap() if device.get("has_touch") else sentence.click()
        page.wait_for_timeout(600)
        hint = page.evaluate(HINT)
        _shot(page, f"first-look-chosen-{device['width']}")
    # Assert
    assert hint["shown"] is False


def test_the_hint_of_a_sentence_is_whole_and_clear_of_its_lines(
    evidence_host, mounted_browser
):  # noqa: F811
    # Arrange
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, **DESKTOP, locale="ja-JP") as page:
        sentence = _sentence(page)
        # Act
        sentence.hover()
        page.wait_for_timeout(400)
        hint = page.evaluate(HINT)
        _shot(page, "first-look-hint")
    # Assert
    assert hint == {
        "shown": True,
        "whole": True,
        "covers": False,
        "text": "根拠の数値 3件 · 不一致：fig2",
    }


def test_nothing_of_the_pdf_stays_over_the_html_view(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, **DESKTOP) as page:
        _sentence(page).click()
        page.wait_for_timeout(500)
        # Act
        page.evaluate(
            "document.querySelector('.lp-reader-document').closest('.lp-format-panel').hidden = true"
        )
        page.wait_for_timeout(300)
        hidden = page.evaluate("document.querySelector('.lp-support-layer').hidden")
    # Assert
    assert hidden is True


@pytest.mark.parametrize("device", [DESKTOP, PHONE], ids=["computer", "phone"])
def test_a_japanese_visitor_meets_no_english_word_of_the_reader(
    evidence_host, mounted_browser, device
):  # noqa: F811
    # Arrange
    found = set()
    with _reader(mounted_browser, **device, locale="ja-JP") as page:
        page.wait_for_function(
            "/件/.test(document.querySelector('.lp-claim-summary-totals')?.textContent || '')"
        )
        page.locator(".rpdf-nav-pages button", has_text="1 ページ").wait_for(
            state="attached"
        )
        if device is PHONE:
            page.locator(".lp-reader-evidence-toggle").tap()
        # Act: the panes one after the other.
        for tab in ("#lp-all-claims-tab", "#lp-selection-tab", "#lp-comments-tab"):
            page.locator(tab).click()
            page.wait_for_timeout(500)
            found.update(page.evaluate(ENGLISH))
        _shot(page, f"first-look-japanese-{device['width']}")
    # Assert
    assert found == set()


def test_the_right_click_menu_speaks_japanese(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, **DESKTOP, locale="ja-JP") as page:
        # Act
        _open_pdf_menu(page)
        page.wait_for_timeout(400)
        words = " ".join(page.get_by_role("menuitem").all_inner_texts())
        _shot(page, "first-look-menu")
    # Assert
    assert [
        w
        for w in ("Zoom", "Fit", "Full", "Open", "Download ", "Comment", "colours")
        if w in words
    ] == [], words
