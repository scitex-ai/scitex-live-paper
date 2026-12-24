"""The exported static site shows times in the reader's own zone (real Chromium, no mocks)."""

from __future__ import annotations

import functools
import json
import shutil
import threading
from http.server import ThreadingHTTPServer

import pytest

from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.claims import render_claims_sidebar
from scitex_live_paper._renderer.viewer import render_viewer

from .test_paper_version_browser import BUNDLE_MIN, IN_SLOT, QuietHandler, _shot, browser  # noqa: F401

RECORDED = "2026-12-24T15:12:00+00:00"


@pytest.fixture
def site(tmp_path):
    """The exported site of a paper whose every time is 15:12 UTC, served over HTTP."""
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    registry = json.loads((bundle / "claims.json").read_text())
    for claim in registry["claims"]:
        claim.update(registered_at=RECORDED, verified_at=RECORDED)
    (bundle / "claims.json").write_text(json.dumps(registry))
    (bundle / "state.yaml").write_text(f'stage: draft\nversion: paper-v0.3\nbuilt_at: "{RECORDED}"\n')
    out = tmp_path / "site"
    render_viewer(bundle_module.load(bundle), out, project_label="example-paper")
    render_claims_sidebar(bundle_module.load(bundle), out, project_label="example-paper")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(out)))
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    yield out, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    worker.join(timeout=5)
    server.server_close()


def _in_tokyo(browser, url, look, shot, **options):  # noqa: F811
    context = browser.new_context(viewport={"width": 1440, "height": 900}, timezone_id="Asia/Tokyo", **options)
    try:
        page = context.new_page()
        page.goto(url)
        seen = look(page)
        _shot(page, shot)
        return seen
    finally:
        context.close()


def test_the_claims_page_shows_when_in_the_readers_own_zone(browser, site):  # noqa: F811
    # Arrange
    _out, address = site

    def look(page):
        page.locator(".lp-claim-summary").first.click()
        page.wait_for_function("document.querySelector('time').textContent.includes('00:12')")
        return page.locator(".lp-claim-panel:not([hidden]) time").all_inner_texts()

    # Act
    shown = _in_tokyo(browser, f"{address}/claims.html", look, "static-claims-times")
    # Assert
    assert shown == ["2026-12-25 00:12", "2026-12-25 00:12"]


def test_without_a_script_a_time_names_its_zone(browser, site):  # noqa: F811
    # Arrange
    _out, address = site

    def look(page):
        return page.locator("time").first.text_content()

    # Act
    shown = _in_tokyo(browser, f"{address}/claims.html", look, "static-claims-no-script", java_script_enabled=False)
    # Assert
    assert shown == "2026-12-24 15:12 UTC"


@pytest.mark.parametrize("page_name", ["viewer.html", "claims.html"])
def test_the_version_label_names_the_readers_own_day(browser, site, page_name):  # noqa: F811
    # Arrange
    _out, address = site

    def look(page):
        page.locator(IN_SLOT).wait_for(state="visible")
        return page.locator(IN_SLOT).inner_text().strip(), page.title().rpartition(" · ")[2]

    # Act
    shown = _in_tokyo(browser, f"{address}/{page_name}", look, f"static-version-{page_name[:6]}")
    # Assert
    assert shown == ("paper-v0.3 · 2026-12-25", "2026-12-25")
