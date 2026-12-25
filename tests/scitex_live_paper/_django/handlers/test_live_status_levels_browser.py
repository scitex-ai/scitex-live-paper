"""Honest verdicts, the source version and the re-check level, in Chromium (no mocks).

A bundle whose provider (scitex-clew's verification levels) wrote a
``verification`` block per claim -- verified at level 2, unverifiable (the
source changed), contradicted -- and a ``source-version.json``. A Japanese
reader sees 元資料一致 / つながりを確認できません / 食い違いあり on the
chips (the unverifiable one never as a pass or as wrong), the source-version
sentence with its history link in the header, and a 再確認 level selector
whose level 3 the host enabled and level 4 is not offered yet; checking at level 3
asks the server for level 3.
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest
from django.test import override_settings
from django.urls import include, path

from scitex_live_paper import BundleContext, BundleSource, mount

from .test_evidence_pages import make_report
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "bundle-min"
SOURCE_VERSION = {
    "schema": "scitex-clew.source-version", "schema_version": "1.0.0", "short": "abc1234",
    "commit": "abc1234def", "committed_at": "2026-12-17T01:38:00+09:00", "dirty": False,
    "commit_url": "https://git.example/p/commit/abc1234def",
    "history_url": "https://git.example/p/commits/abc1234def",
    "summary": {"ja": "この記事は 2026-12-17 版（コミット abc1234、2026-12-17 01:38）の資料から作成",
                "en": "This article was built from the 2026-12-17 version of the sources (commit abc1234)."},
}
VERDICTS = {
    "claim_a1b2c3d4e5f6": {"verdict": "verified", "achieved_level": 2,
                           "reason": {"en": "the stated value matches the source", "ja": "記載の値が元資料と一致"}},
    "claim_f6e5d4c3b2a1": {"verdict": "unverifiable", "achieved_level": 0,
                           "reason": {"en": "the source file changed", "ja": "元資料が変わった"},
                           "label": {"en": "Link cannot be proven (the source file changed); the result may still be right",
                                     "ja": "つながりを確認できません（元資料が変わった）。結果が誤りとは限りません"}},
    "claim_999888777666": {"verdict": "contradicted", "achieved_level": 2,
                           "reason": {"en": "the source holds another value", "ja": "元資料の値が異なる"}},
}


def _report():
    report = make_report()
    template = report["claims"][0]
    claims = []
    for claim_id, verification in VERDICTS.items():
        claim = copy.deepcopy(template)
        claim["claim_id"] = claim_id
        claim["state"] = "supported" if verification["verdict"] == "verified" else "not_supported"
        claim["verification"] = verification
        claims.append(claim)
    report["claims"] = claims
    return report


@pytest.fixture
def verdict_host(tmp_path):
    bundle = tmp_path / "bundle"
    shutil.copytree(FIXTURE, bundle)
    (bundle / "source-version.json").write_text(json.dumps(SOURCE_VERSION, ensure_ascii=False))
    context = BundleContext(
        source=BundleSource.from_directory(bundle),
        evidence_report=_report(),
        resource_root=bundle,
        live_check_levels=(1, 2, 3),
        api_base="/mounted/paper/api/",
    )
    urlconf = type("VerdictURLConf", (), {"urlpatterns": [
        path("mounted/paper/", include(mount(resolver=lambda request, **_: context))),
    ]})
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]):
        yield bundle


CHIPS = """() => Object.fromEntries([...document.querySelectorAll('.lp-claim[data-claim-id]')]
  .map((row) => [row.dataset.claimId, [row.querySelector('.lp-claim-status').textContent,
                 row.querySelector('.lp-claim-status').dataset.status,
                 row.querySelector('.lp-claim-status').title]]))"""
LEVELS = """() => [...document.querySelectorAll('.lp-live-recheck-level option')]
  .map((o) => [o.value, o.disabled, o.textContent])"""


def test_a_japanese_reader_sees_honest_verdicts_the_source_version_and_levels(verdict_host, mounted_browser):
    # Arrange
    with _reader(mounted_browser, 1_440, 900, locale="ja-JP", timezone_id="Asia/Tokyo") as page:
        page.wait_for_selector('.lp-claim[data-verification="contradicted"]')
        page.wait_for_selector("#live-paper-source-version")
        chips = page.evaluate(CHIPS)
        header = page.locator("#live-paper-source-version").inner_text()
        history = page.locator("#live-paper-source-version a", has_text="履歴").get_attribute("href")
        levels = page.evaluate(LEVELS)
        # Act: re-check at level 3 (the host enabled it).
        page.select_option(".lp-live-recheck-level", "3")
        with page.expect_request(lambda request: "live-status?level=3" in request.url) as asked:
            page.locator(".lp-live-recheck-button").click()
        level_url = asked.value.url
        _shot(page, "verdicts-source-version-levels-ja")
        errors = page.lp_errors
    verified, unverifiable, contradicted = (chips[c] for c in VERDICTS)
    # Assert
    assert (
        verified[:2], unverifiable[:2], "結果が誤りとは限りません" in unverifiable[2], contradicted[:2],
        header.startswith("この記事は 2026-12-17 版"), history,
        [(v, d) for v, d, _ in levels], "近日提供" in levels[3][2],
        "level=3" in level_url, errors,
    ) == (
        ["元資料一致", "verification-verified"],
        ["つながりを確認できません", "verification-unverifiable"], True,
        ["食い違いあり", "verification-contradicted"],
        True, SOURCE_VERSION["history_url"],
        [("1", False), ("2", False), ("3", False), ("4", True)], True,
        True, [],
    ), (chips, header, levels)


@pytest.mark.parametrize(
    ("locale", "said"),
    [
        ("en-US", ["Check by", "Comparing the records", "Comparing with the source", "Running it again",
                   "Running it again in a clean environment (coming soon)"]),
        ("ja-JP", ["確認のしかた", "記録と照合する", "元資料と照合する", "計算し直す",
                   "隔離環境で計算し直す （近日提供）"]),
    ],
)
def test_the_kind_of_check_reads_as_a_choice_and_not_as_a_result(verdict_host, mounted_browser, locale, said):
    # Arrange
    with _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        page.wait_for_selector(".lp-live-recheck-level")
        # Act
        shown = page.evaluate("""() => {
          const kind = document.querySelector('.lp-live-recheck-level').closest('label, .lp-live-recheck');
          return [...kind.querySelectorAll('span:not(.lp-live-recheck-when), option')].map((node) => node.textContent);
        }""")
    # Assert
    assert shown == said


# Each line of the pane's verdict box: its width relative to the box, and its number of text lines.
PANE_LINES = """() => {
  const box = document.querySelector('.lp-claim-detail .lp-evidence-summary');
  const width = box.getBoundingClientRect().width;
  return Object.fromEntries(['.lp-evidence-state', '.lp-verification-line', '.lp-check-scope']
    .map((name) => [name, box.querySelector(name)]).filter(([, node]) => node).map(([name, node]) => {
      const range = document.createRange();
      range.selectNodeContents(node);
      const rows = new Set([...range.getClientRects()].map((r) => Math.round(r.top)));
      return [name, [node.getBoundingClientRect().width > 0.8 * width, rows.size <= 4]];
    }));
}"""


def _pane(browser, claim_id, width, height):
    """Layout and text of the selected claim's pane, as a Japanese reader gets it."""
    with _reader(browser, width, height, locale="ja-JP") as page:
        page.wait_for_selector('.lp-claim[data-verification="contradicted"]', state="attached")
        page.evaluate("id => { location.hash = 'claim-' + id; }", claim_id)
        pane = page.locator(f".lp-claim-detail[data-claim-id='{claim_id}']")
        pane.locator(".lp-verification-line").wait_for()
        _shot(page, f"selected-claim-{claim_id[-4:]}-{width}-ja")
        return page.evaluate(PANE_LINES), pane.inner_text()


@pytest.mark.parametrize(("width", "height"), [(1_440, 900), (390, 844)])
@pytest.mark.parametrize("claim_id", list(VERDICTS))
def test_every_line_of_the_verdict_has_the_width_of_the_pane(verdict_host, mounted_browser, claim_id, width, height):
    # Arrange
    good = [True, True]
    # Act
    lines, _ = _pane(mounted_browser, claim_id, width, height)
    # Assert
    assert {name: line for name, line in lines.items() if line != good} == {}


def test_a_japanese_reader_gets_the_selected_claims_pane_in_japanese(verdict_host, mounted_browser):
    # Arrange
    claim_id = next(iter(VERDICTS))
    english = ("Supported by evidence", "Source:", "Previous claim", "Next claim", "Next needing", "Details", "Open full")
    # Act
    _, text = _pane(mounted_browser, claim_id, 1_440, 900)
    # Assert
    assert [word for word in english if word in text] == [], text
