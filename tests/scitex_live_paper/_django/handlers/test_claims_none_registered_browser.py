"""A paper without any registered number says so, and claims no check, in Chromium.

A real mounted Django server and the real reader (no mocks). The bundle has a
``source-version.json`` whose sentence speaks of the numbers' sources, as an
evidence provider writes it even when there are none. A reader must not take
such a page for a checked one: it says that no number is connected, shows no
"last check", offers no evidence download, and says how a number is connected.
The same bundle with its numbers keeps the provider's sentence; only the times
are the reader's own.
"""

from __future__ import annotations

import json

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

SOURCE_VERSION = {
    "short": "abc1234",
    "committed_at": "2026-12-24T15:12:00+00:00",
    "dirty": True,
    "summary": {
        "en": "This article was built from the 2026-12-24 version of the sources (commit abc1234, "
        "2026-12-24 15:12); the source files of the claims are as committed, other files have "
        "uncommitted changes.",
        "ja": "この記事は 2026-12-24 版（コミット abc1234、2026-12-24 15:12）の資料から作成"
        "（数値の元資料はコミットのまま。ほかのファイルに未コミットの変更あり）",
    },
}
LINE = "#live-paper-source-version"


def _paper(host, *, numbers, **version):
    root = host.roots["alice"]
    (root / "source-version.json").write_text(
        json.dumps({**SOURCE_VERSION, **version}, ensure_ascii=False)
    )
    if not numbers:
        registry = root / "claims.json"
        registry.write_text(json.dumps({**json.loads(registry.read_text()), "claims": []}))
        host.reports["alice"]["claims"] = []


def _open(browser, locale, width=1_440, height=900):
    return _reader(browser, width, height, locale=locale, timezone_id="Asia/Tokyo")


@pytest.mark.parametrize(
    ("locale", "dirty", "said"),
    [
        ("en-US", True,
         "This article was built from the 2026-12-25 version of the project (commit abc1234, 2026-12-25 00:12) "
         "and later changes that are not committed. No number is connected to data yet."),
        ("ja-JP", True,
         "この記事は 2026-12-25 版（コミット abc1234、2026-12-25 00:12）と、その後の未コミットの変更から作成。"
         "データにつながった数値は、まだありません。"),
        ("en-US", False,
         "This article was built from the 2026-12-25 version of the project (commit abc1234, 2026-12-25 00:12). "
         "No number is connected to data yet."),
        ("ja-JP", False,
         "この記事は 2026-12-25 版（コミット abc1234、2026-12-25 00:12）から作成。"
         "データにつながった数値は、まだありません。"),
    ],
)
def test_the_line_above_the_paper_says_that_no_number_is_connected(
    evidence_host, mounted_browser, locale, dirty, said  # noqa: F811
):
    # Arrange
    _paper(evidence_host, numbers=False, dirty=dirty)
    # Act
    with _open(mounted_browser, locale) as page:
        page.wait_for_selector(LINE)
        _shot(page, f"no-numbers-{locale[:2]}")
        shown = page.locator(LINE).inner_text().strip()
    # Assert
    assert shown == said


def test_a_record_without_a_commit_time_still_says_that_no_number_is_connected(
    evidence_host, mounted_browser  # noqa: F811
):
    # Arrange
    _paper(evidence_host, numbers=False, committed_at=None, dirty=False)
    # Act
    with _open(mounted_browser, "en-US") as page:
        page.wait_for_selector(LINE)
        shown = page.locator(LINE).inner_text().strip()
    # Assert
    assert shown == "This article was built from commit abc1234. No number is connected to data yet."


@pytest.mark.parametrize(
    ("locale", "said"),
    [
        ("en-US", SOURCE_VERSION["summary"]["en"]),
        ("ja-JP", SOURCE_VERSION["summary"]["ja"]),
    ],
)
def test_with_numbers_the_providers_sentence_stays_with_the_readers_own_time(
    evidence_host, mounted_browser, locale, said  # noqa: F811
):
    # Arrange
    _paper(evidence_host, numbers=True)
    # Act
    with _open(mounted_browser, locale) as page:
        page.wait_for_selector(LINE)
        shown = page.locator(LINE).inner_text().strip()
    # Assert
    assert shown == said.replace("2026-12-24 15:12", "2026-12-25 00:12").replace("2026-12-24", "2026-12-25")


@pytest.mark.parametrize("locale", ["en-US", "ja-JP"])
def test_without_numbers_no_check_and_no_kind_of_check_is_shown(evidence_host, mounted_browser, locale):  # noqa: F811
    # Arrange
    _paper(evidence_host, numbers=False)
    # Act
    with _open(mounted_browser, locale) as page:
        page.wait_for_function("document.getElementById('live-paper-root')._livePaperLiveStatus")
        shown = page.locator("#live-paper-live-recheck").count()
    # Assert
    assert shown == 0


@pytest.mark.parametrize(("numbers", "offered"), [(False, False), (True, True)])
def test_the_evidence_download_is_offered_only_with_numbers(
    evidence_host, mounted_browser, numbers, offered  # noqa: F811
):
    # Arrange
    _paper(evidence_host, numbers=numbers)
    # Act
    with _open(mounted_browser, "en-US") as page:
        page.wait_for_selector("[data-single-file-download][href]", state="attached")
        page.locator(".lp-pdf-variants > summary").click()
        shown = page.locator("[data-bundle-download]").is_visible()
    # Assert
    assert shown is offered


@pytest.mark.parametrize(
    ("locale", "said"),
    [
        ("en-US", "The author can do this in SciTeX Writer: select the whole number, right-click it, choose “Link to "
                  "source” and the file it comes from. Then choose “Manuscript” beside “Compile”, and compile."),
        ("ja-JP", "著者は SciTeX Writer で登録できます。数値全体を選んで右クリックし、「Link to source」で元のファイルを選びます。"
                  "次に「Compile」の隣で「Manuscript」を選び、コンパイルします。"),
    ],
)
def test_without_numbers_the_pane_says_how_to_connect_one(evidence_host, mounted_browser, locale, said):  # noqa: F811
    # Arrange
    _paper(evidence_host, numbers=False)
    # Act
    with _open(mounted_browser, locale) as page:
        shown = page.locator(".lp-no-claims-how").inner_text()
    # Assert
    assert shown == said


@pytest.mark.parametrize(
    ("locale", "numbers", "named"),
    [
        ("en-US", False, "HTML view (offline, one file)"),
        ("ja-JP", False, "HTML 版（オフラインで開ける 1 ファイル）"),
        ("en-US", True, "HTML with claims (offline, one file)"),
    ],
)
def test_the_one_file_download_speaks_of_claims_only_where_there_are_some(
    evidence_host, mounted_browser, locale, numbers, named  # noqa: F811
):
    # Arrange
    _paper(evidence_host, numbers=numbers)
    # Act
    with _open(mounted_browser, locale) as page:
        page.wait_for_selector("[data-single-file-download]:not([hidden])", state="attached")
        page.locator(".lp-pdf-variants summary").click()
        _shot(page, f"html-view-label-{locale[:2]}-{'some' if numbers else 'none'}")
        shown = page.locator("[data-single-file-download] .lp-download-label").inner_text().strip()
    # Assert
    assert shown == named
