"""The paper's version is visible beside the project label (real Chromium).

A reader, or a reviewer who read an older draft, must see which version of
the paper is on screen. Checked on the static viewer served over HTTP (the
SDK header mounts and the version moves into its project slot) and on both
one-file exports opened alone from disk (file://), with no page error.

Screenshots go to ``LP_SCREENSHOT_DIR`` when it is set. Skips cleanly
without Playwright/Chromium (the CI browser leg sets ``LP_REQUIRE_BROWSER=1``).
"""

from __future__ import annotations

import functools
import os
import shutil
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.single_file import pack_page, pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright.sync_api import sync_playwright
else:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from _reference_provider import (  # noqa: F401
    ref_bundle,
    ref_project,
    ref_report,
    ref_report_file,
)

BUNDLE_MIN = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
STATE = "stage: draft\nversion: paper-v0.3\nbuilt_at: 2026-12-03\n"
LABEL = "paper-v0.3 · 2026-12-03"
IN_SLOT = ".stx-app-header__slot--project-selector [data-lp-paper-version]"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        try:
            chromium = playwright.chromium.launch()
        except Exception as error:
            if os.environ.get("LP_REQUIRE_BROWSER") == "1":
                raise
            pytest.skip(f"Chromium unavailable: {str(error).splitlines()[0]}")
        try:
            yield chromium
        finally:
            chromium.close()


def _shot(page, name):
    directory = os.environ.get("LP_SCREENSHOT_DIR")
    if directory:
        Path(directory).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(directory) / f"{name}.png"))


def _site(tmp_path: Path) -> Path:
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    (bundle / "state.yaml").write_text(STATE)
    out = tmp_path / "site"
    render_viewer(bundle_module.load(bundle), out, project_label="example-paper")
    return out


def _seen(browser, url, shot, ready=None):
    """(text in the header slot, visible?, page errors) for the page at *url*."""
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    try:
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        version = page.locator(IN_SLOT)
        version.wait_for(state="visible", timeout=15_000)
        if ready:
            page.wait_for_selector(ready, timeout=15_000)
        _shot(page, shot)
        return version.inner_text().strip(), version.is_visible(), errors
    finally:
        context.close()


def test_the_served_viewer_shows_the_version_beside_the_project(browser, tmp_path):
    # Arrange
    out = _site(tmp_path)
    handler = functools.partial(QuietHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    # Act
    try:
        seen = _seen(
            browser,
            f"http://127.0.0.1:{server.server_port}/viewer.html",
            "paper-version-static-viewer",
            ready=".lp-page canvas",
        )
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()
    # Assert
    assert seen == (LABEL, True, [])


def test_the_one_file_viewer_shows_the_version_offline(browser, tmp_path):
    # Arrange
    out = _site(tmp_path)
    packed = pack_viewer(out / "viewer.html", tmp_path / "packed.html")
    alone = tmp_path / "mailed" / "viewer.html"
    alone.parent.mkdir()
    shutil.copyfile(packed.path, alone)
    # Act
    seen = _seen(
        browser, alone.as_uri(), "paper-version-one-file-viewer", ready=".lp-page canvas"
    )
    # Assert
    assert seen == (LABEL, True, [])


def test_the_one_file_paper_shows_the_version_offline(
    browser, tmp_path, ref_bundle, ref_report_file, ref_project
):
    # Arrange
    from scitex_live_paper._cli.render import render_site

    (Path(ref_bundle) / "state.yaml").write_text(STATE)
    out = tmp_path / "site"
    render_site(
        ref_bundle,
        out,
        evidence_report=ref_report_file,
        evidence_root=ref_project,
        project_label="example-paper",
    )
    packed = pack_page(out / "paper.html", tmp_path / "packed.html")
    alone = tmp_path / "mailed" / "paper.html"
    alone.parent.mkdir()
    shutil.copyfile(packed.path, alone)
    # Act
    seen = _seen(browser, alone.as_uri(), "paper-version-one-file-paper")
    # Assert
    assert seen == (LABEL, True, [])
