"""Honest verdicts, the source version and the re-check level, in Chromium (no mocks).

A bundle whose provider (scitex-clew's verification levels) wrote a
``verification`` block per claim -- verified at level 2, unverifiable (the
source changed), contradicted -- and a ``source-version.json``. A Japanese
reader sees 確認済み（レベル 2）/ つながりを確認できません / 食い違いあり on the
chips (the unverifiable one never as a pass or as wrong), the source-version
sentence with its history link in the header, and a 再確認 level selector
whose level 3 the host enabled and level 4 stays premium; checking at level 3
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
    with _reader(mounted_browser, 1_440, 900, locale="ja-JP") as page:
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
        [(v, d) for v, d, _ in levels], "有料" in levels[3][2],
        "level=3" in level_url, errors,
    ) == (
        ["確認済み（レベル 2）", "verification-verified"],
        ["つながりを確認できません", "verification-unverifiable"], True,
        ["食い違いあり", "verification-contradicted"],
        True, SOURCE_VERSION["history_url"],
        [("1", False), ("2", False), ("3", False), ("4", True)], True,
        True, [],
    ), (chips, header, levels)
