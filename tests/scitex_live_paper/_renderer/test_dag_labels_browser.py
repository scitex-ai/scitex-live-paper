"""The labels of the static graph page are text (real Chromium).

The graph file comes with the bundle, which other people write. With HTML labels
a label could load a picture from elsewhere and so report who reads the paper.
The graph used here also asks, in its own text, to have HTML labels back.

Skips cleanly without Playwright/Chromium (the CI browser leg sets
``LP_REQUIRE_BROWSER=1``).
"""

from __future__ import annotations

import functools
import os
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from scitex_live_paper._cli.render import render_site

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright.sync_api import sync_playwright
else:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

BUNDLE_MIN = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
ASKS_FOR_HTML = '%%{init: {"htmlLabels": true, "flowchart": {"htmlLabels": true}}}%%\n'


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


@pytest.fixture
def graph_page(tmp_path):
    """(names requested from the server, text of the drawn graph)."""
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    graph = bundle / "dag.mmd"
    graph.write_text(
        ASKS_FOR_HTML
        + graph.read_text().replace("<br/>", "<br/><img src=from-elsewhere>", 1)
    )
    site = tmp_path / "site"
    render_site(bundle, site)
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(site))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    requested: list[str] = []
    try:
        with sync_playwright() as playwright:
            try:
                chromium = playwright.chromium.launch()
            except Exception as error:
                if os.environ.get("LP_REQUIRE_BROWSER") == "1":
                    raise
                pytest.skip(f"Chromium unavailable: {str(error).splitlines()[0]}")
            page = chromium.new_page()
            page.on("request", lambda r: requested.append(r.url.rsplit("/", 1)[-1]))
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/dag.html")
            page.wait_for_selector("#lp-dag-source svg g.node")
            page.wait_for_load_state("networkidle")
            drawn = page.locator("#lp-dag-source svg").text_content()
            chromium.close()
        yield requested, drawn
    finally:
        server.shutdown()
        server.server_close()


def test_a_label_loads_no_picture(graph_page):
    # Arrange
    requested, _ = graph_page
    # Act
    loaded = "from-elsewhere" in requested
    # Assert
    assert not loaded, requested


def test_the_label_keeps_its_words(graph_page):
    # Arrange
    _, drawn = graph_page
    # Act
    words = "01_download.py" in drawn
    # Assert
    assert words, drawn
