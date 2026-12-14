"""The single-file Live Paper, opened by double-click, in a real browser.

The annotated manuscript page is rendered from a REAL provider's report
(``_reference_provider``), packed with ``pack_page``, and the one file is
copied ALONE into an empty directory and opened from disk (``file://``), the
way a reader opens a mailed attachment. Checks: the page's scripts run (the
ready marker), a claim mark opens the evidence panel with its graph, and the
browser requests nothing but the file itself.

Skips cleanly when Playwright or a Chromium build is not available (the CI
browser leg sets ``LP_REQUIRE_BROWSER=1`` so it fails instead).
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest
from scitex_live_paper._renderer.single_file import pack_page

REQUIRE_BROWSER = os.environ.get("LP_REQUIRE_BROWSER") == "1"

if REQUIRE_BROWSER:
    from playwright import sync_api
else:
    sync_api = pytest.importorskip("playwright.sync_api")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from _reference_provider import (  # noqa: F401
    draw,
    ref_bundle,
    ref_project,
    ref_report,
    ref_report_file,
    ref_site,
)


@pytest.fixture(scope="module")
def browser():
    pw = sync_api.sync_playwright().start()
    try:
        try:
            b = pw.chromium.launch()
        except Exception as exc:  # no browser build installed
            reason = f"no Chromium for Playwright: {str(exc).splitlines()[0]}"
            if REQUIRE_BROWSER:
                pytest.fail(reason)
            pytest.skip(reason)
        yield b
        b.close()
    finally:
        pw.stop()


@pytest.fixture
def lone_file(ref_site, tmp_path):
    out, _result, _packet = ref_site
    packed = pack_page(out / "paper.html", tmp_path / "packed" / "paper.html")
    alone = tmp_path / "mailed" / "live-paper.html"
    alone.parent.mkdir()
    shutil.copyfile(packed.path, alone)
    return alone


def test_the_lone_file_works_offline(browser, lone_file):
    # Arrange
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    pg = ctx.new_page()
    errors: list[str] = []
    requests: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("request", lambda r: requests.append(r.url))
    # Act
    pg.goto(lone_file.as_uri())
    pg.wait_for_selector("html[data-lp-paper-ready]", state="attached")
    pg.locator("mark.lp-claim-span a").first.click()
    pg.wait_for_selector("#lp-claim-panel:not([hidden])")
    observed = {
        "panel_graph": pg.locator("#lp-claim-panel .lp-claim-graph").count() > 0,
        "deep_link": pg.evaluate("location.hash").startswith("#claim-"),
        "errors": errors,
        "other_requests": [
            u for u in requests if u != lone_file.as_uri() and not u.startswith("data:")
        ],
    }
    ctx.close()
    # Assert
    assert observed == {
        "panel_graph": True,
        "deep_link": True,
        "errors": [],
        "other_requests": [],
    }


# EOF
