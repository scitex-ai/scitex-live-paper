"""The reader speaks the shell's language, in Chromium (no mocks).

A visitor whose language is Japanese (the browser asks for ``ja``; Django's
LocaleMiddleware activates it and the SDK shell puts it on ``<html lang>``)
sees the reader's own words in plain Japanese: the pane tabs, the claim
summary, the Key, the claim kinds and the coverage line. The dashed coverage
marks stay off the paper until the coverage list is opened.
"""

from __future__ import annotations

from .handlers.test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .handlers.test_evidence_pages_browser import mounted_browser  # noqa: F401
from .handlers.test_evidence_pages_claim_detail_browser import _prepare
from .handlers.test_pdf_enlarge_browser import _paper_with_open_values
from .handlers.test_pdf_reader_pages_browser import _reader, _shot

SHOWN_MARKS = """() => [...document.querySelectorAll('.lp-coverage-mark')]
  .filter((m) => m.getBoundingClientRect().width > 0).length"""


def _text(page, selector):
    return page.locator(selector).first.inner_text().strip()


def test_a_japanese_visitor_reads_the_reader_in_plain_japanese(evidence_host, mounted_browser):
    # Arrange
    with _reader(mounted_browser, 1_440, 900, locale="ja-JP") as page:
        # Act
        page.wait_for_function("/件/.test(document.querySelector('.lp-claim-summary-totals')?.textContent || '')")
        page.wait_for_function("/登録もれ/.test(document.querySelector('#live-paper-coverage')?.textContent || '')")
        words = {
            "lang": page.evaluate("document.documentElement.lang"),
            "selected": _text(page, "#lp-selection-tab"),
            "all": _text(page, "#lp-all-claims-tab"),
            "comments": _text(page, "#lp-comments-tab"),
            "key": _text(page, ".lp-claim-legend summary"),
            "verified_key": page.locator('.lp-claim-legend li[data-group="verified"] > span:last-child').text_content(),
            "totals": _text(page, ".lp-claim-summary-totals"),
            "states": _text(page, ".lp-claim-summary-states"),
            "values_tab": page.locator("#lp-claim-type-value").text_content(),
            "search": page.locator(".lp-claim-filters input").get_attribute("placeholder"),
        }
        _shot(page, "reader-japanese")
        errors = page.lp_errors
    # Assert
    assert (words, errors) == ({
        "lang": words["lang"] if words["lang"].startswith("ja") else "ja expected",
        "selected": "選んだ数値",
        "all": words["all"] if words["all"].startswith("すべての数値（") else "すべての数値（n） expected",
        "comments": "コメント",
        "key": "色の見方",
        "verified_key": "確認済み：元資料と一致",
        "totals": words["totals"] if words["totals"].endswith("件") else "n件 expected",
        "states": words["states"] if "確認済み" in words["states"] and "未確認" in words["states"] else "states expected",
        "values_tab": words["values_tab"] if words["values_tab"].startswith("数値") else "数値 expected",
        "search": "数値を検索",
    }, []), words


def test_coverage_marks_stay_off_the_paper_until_the_list_is_opened(evidence_host, mounted_browser):
    # Arrange: three pages whose result values no claim marks.
    _paper_with_open_values(evidence_host)
    with _reader(mounted_browser, 1_440, 900, locale="ja-JP") as page:
        status = page.locator("#lp-all-claims-panel #live-paper-coverage")
        page.wait_for_selector("#live-paper-coverage .lp-coverage-findings summary")
        page.wait_for_function("document.querySelectorAll('.lp-coverage-mark').length > 0")
        before = page.evaluate(SHOWN_MARKS)
        summary = _text(page, "#live-paper-coverage summary")
        # Act
        status.locator("summary").click()
        page.wait_for_function(f"({SHOWN_MARKS})() > 0")
        after = page.evaluate(SHOWN_MARKS)
        _shot(page, "coverage-opened-japanese")
        errors = page.lp_errors
    # Assert
    assert (before, after > 0, "登録されていない箇所" in summary, errors) == (0, True, True, []), summary


#: The reader's own words of the selected claim and the page list, in English.
ENGLISH = (
    "Previous claim", "Next claim", "Next needing inspection", "Source:", "Evidence graph",
    "Open full evidence graph", "Details", "Not supported", "Pages & bookmarks", "Bookmarks", "Checks", "Locator",
    "in reading order", "Where the evidence broke", "Claim ", "Mismatched",
)


def test_a_japanese_visitor_reads_the_selected_claim_in_japanese(evidence_host, mounted_browser):
    # Arrange: the claim "value" (not supported, with its chain).
    _prepare(evidence_host)
    with _reader(mounted_browser, 1_440, 900, "#claim-value", locale="ja-JP") as page:
        pane = page.locator("#live-paper-claims .lp-claim-detail")
        # Act
        pane.locator(".lp-claim-dag .lp-claim-chain").wait_for()
        page.wait_for_timeout(400)
        pane.locator(".lp-claim-more > summary").click()
        _shot(page, "selected-claim-japanese")
        shown = pane.inner_text() + "\n" + "\n".join(page.locator(".rpdf-navigation").all_inner_texts())
        kinds = set(pane.locator(".lp-chain-kind").all_inner_texts())
        errors = page.lp_errors
    # Assert
    english = [word for word in ENGLISH if word in shown]
    assert (english, "前の数値" in shown, "しおり" in shown, "数値・文" in kinds, kinds & {"claim", "run", "input", "output"}, errors) == (
        [], True, True, True, set(), []), shown


#: A Japanese reader inside an English page translates for a row that is not in the page yet.
DETACHED_ROW = """async () => {
  const { t } = await import('/static/live_paper/js/i18n.js');
  document.documentElement.lang = 'en';
  document.getElementById('live-paper-root').lang = 'ja';
  return t('Source match', {}, document.createElement('li'));
}"""


def test_a_row_under_construction_speaks_the_language_of_the_reader(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1_440, 900, locale="ja-JP") as page:
        # Act
        badge = page.evaluate(DETACHED_ROW)
    # Assert
    assert badge == "元資料一致"
