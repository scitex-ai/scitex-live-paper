"""The single-file PDF viewer, opened by double-click, in a real browser.

The viewer page is rendered from the ``bundle-min`` fixture (its first claim
anchored on page 1, the fixture PDF's only page), packed with
``pack_viewer``, and the one file is copied ALONE into an empty directory
and opened from disk (``file://``). Checks: PDF.js renders the page (a
canvas), the claim anchor is drawn in its status colour, clicking it opens
the claim panel for that claim, and the browser requests nothing but the
file itself and the blob: URLs made from it, with no page error.

Skips cleanly when Playwright or a Chromium build is not available (the CI
browser leg sets ``LP_REQUIRE_BROWSER=1`` so it fails instead).
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

REQUIRE_BROWSER = os.environ.get("LP_REQUIRE_BROWSER") == "1"

if REQUIRE_BROWSER:
    from playwright import sync_api
else:
    sync_api = pytest.importorskip("playwright.sync_api")

BUNDLE_MIN = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
_CLAIM = "claim_a1b2c3d4e5f6"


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
def lone_file(tmp_path: Path) -> Path:
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    claims_path = bundle / "claims.json"
    claims = json.loads(claims_path.read_text(encoding="utf-8"))
    claims["claims"][0]["anchor"] = {"page": 1, "bbox": [120.0, 480.0, 360.0, 540.0]}
    claims_path.write_text(json.dumps(claims), encoding="utf-8")
    render_viewer(bundle_module.load(bundle), tmp_path / "site")
    packed = pack_viewer(tmp_path / "site" / "viewer.html", tmp_path / "packed.html")
    alone = tmp_path / "mailed" / "viewer.html"
    alone.parent.mkdir()
    shutil.copyfile(packed.path, alone)
    return alone


def test_the_lone_viewer_file_works_offline(browser, lone_file):
    # Arrange
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    errors: list[str] = []
    failed: list[str] = []
    requests: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("requestfailed", lambda r: failed.append(r.url))
    pg.on("request", lambda r: requests.append(r.url))
    # Act
    pg.goto(lone_file.as_uri())
    pg.wait_for_selector(".lp-page canvas")
    anchor = pg.locator(f'.lp-claim-anchor[data-claim-id="{_CLAIM}"]')
    anchor.click()
    pg.wait_for_selector("#lp-viewer-claim-panel:not([hidden])")
    observed = {
        "verified_class": "lp-status-verified" in (anchor.get_attribute("class") or ""),
        "panel_claim": pg.get_attribute("#lp-viewer-claim-panel", "data-claim-id"),
        "errors": errors,
        "failed": failed,
        "other_requests": [
            u
            for u in requests
            if u != lone_file.as_uri() and not u.startswith(("data:", "blob:"))
        ],
    }
    ctx.close()
    # Assert
    assert observed == {
        "verified_class": True,
        "panel_claim": _CLAIM,
        "errors": [],
        "failed": [],
        "other_requests": [],
    }


# EOF
