"""The static viewer paints only the pages near the viewport, in Chromium.

A real static export (``render_viewer``) of a 12-page manuscript, served over
HTTP and read in a real browser (no mocks): every page box and claim anchor
exists at once, rasters are painted at device-pixel size only near the
viewport and released when the reader scrolls away, and a phone gets the page
at its own width.
"""

from __future__ import annotations

import contextlib
import functools
import os
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.viewer import render_viewer

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright.sync_api import sync_playwright
else:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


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


@pytest.fixture
def site(tmp_path):
    bundle = tmp_path / "bundle"
    shutil.copytree(FIXTURES / "bundle-min", bundle)
    shutil.copyfile(FIXTURES / "twelve-pages.pdf", bundle / "manuscript.pdf")
    out = tmp_path / "site"
    render_viewer(bundle_module.load(bundle), out)
    handler = functools.partial(QuietHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/viewer.html"
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


@contextlib.contextmanager
def _viewer(browser, url, width, height, scale):
    context = browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=scale
    )
    try:
        page = context.new_page()
        page.lp_errors = []
        page.on("pageerror", lambda error: page.lp_errors.append(str(error)))
        page.goto(url)
        page.wait_for_selector("#live-paper-pdf-host .lp-page canvas")
        page.wait_for_timeout(1000)
        yield page
    finally:
        context.close()


PAGES = """() => [...document.querySelectorAll('#live-paper-pdf-host .lp-page')].map((p) => {
  const canvas = p.querySelector('canvas');
  return {
    painted: !!canvas,
    backing: canvas ? canvas.width / canvas.getBoundingClientRect().width : null,
    anchors: p.querySelectorAll('.lp-claim-anchor').length,
    width: p.getBoundingClientRect().width,
  };
})"""


def test_static_viewer_paints_pages_near_the_viewport_at_device_pixels(browser, site):
    # Arrange
    with _viewer(browser, site, 1280, 800, 2) as page:
        at_load = page.evaluate(PAGES)
        # Act: scroll to the last page.
        page.evaluate("window.scrollTo(0, document.scrollingElement.scrollHeight)")
        page.wait_for_function(
            "document.querySelector('#live-paper-pdf-host .lp-page:last-child canvas') !== null"
        )
        page.wait_for_timeout(300)
        at_end = page.evaluate(PAGES)
        errors = page.lp_errors
    # Assert: all 12 boxes; anchors painted without rasters (claim on page 3);
    # 2x backing; page 1 released at the end.
    assert (
        len(at_load),
        sum(p["painted"] for p in at_load) <= 3,
        at_load[2]["anchors"],
        round(at_load[0]["backing"], 2),
        at_end[-1]["painted"],
        at_end[0]["painted"],
        errors,
    ) == (12, True, 1, 2.0, True, False, [])


def test_static_viewer_fits_the_page_to_a_phone(browser, site):
    # Arrange: a 390 px wide phone with a 3x screen.
    width, ratio = 390, 3
    with _viewer(browser, site, width, 844, ratio) as page:
        # Act
        pages = page.evaluate(PAGES)
        overflow = page.evaluate(
            "document.scrollingElement.scrollWidth - document.scrollingElement.clientWidth"
        )
        errors = page.lp_errors
    # Assert: the page fits the screen; backing capped at 2x.
    assert (
        pages[0]["width"] <= width,
        overflow,
        round(pages[0]["backing"], 2),
        errors,
    ) == (
        True,
        0,
        2.0,
        [],
    )
