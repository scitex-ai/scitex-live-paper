"""The one-file viewer lists the paper's citations, as the hub reader does.

WHY THIS FILE EXISTS. The hub reader shows "N claims · K citations" and a
Citations view; the one-file viewer (``render --single-file-viewer``) showed
claims only. Its claims pane now says how many claims and citations the
paper has and switches to the citations (key, state, reference, reason, DOI
link). The viewer is packed into ONE file and opened from disk with the
figure claim's panel checked too: its title reads "Figure 1", not
``\\ref{...}``. Skips cleanly without Playwright/Chromium (the CI browser
leg sets ``LP_REQUIRE_BROWSER=1``).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from scitex_live_paper._renderer.single_file import pack_viewer

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright import sync_api
else:
    sync_api = pytest.importorskip("playwright.sync_api")

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from _reference_provider import ref_bundle, ref_project, ref_report  # noqa: F401
from test_reader_figure_names_and_citations import figure_site  # noqa: F401


@pytest.fixture(scope="module")
def browser():
    pw = sync_api.sync_playwright().start()
    try:
        try:
            b = pw.chromium.launch()
        except Exception as exc:  # no browser build installed
            reason = f"no Chromium for Playwright: {str(exc).splitlines()[0]}"
            if os.environ.get("LP_REQUIRE_BROWSER") == "1":
                pytest.fail(reason)
            pytest.skip(reason)
        yield b
        b.close()
    finally:
        pw.stop()


def test_one_file_viewer_lists_citations_and_names_figures(
    browser,
    figure_site,
    tmp_path,
):
    # Arrange
    packed = pack_viewer(figure_site / "viewer.html", tmp_path / "packed.html")
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(packed.path.as_uri())
    page.wait_for_selector(".lp-viewer-claims-kinds")
    # Act
    totals = page.inner_text(".lp-viewer-claims-totals")
    page.click('.lp-viewer-claims-kinds [data-kind="citations"]')
    rows = page.eval_on_selector_all(
        ".lp-viewer-citation",
        "rows => rows.map(r => [r.dataset.citationKey, r.dataset.status,"
        " (r.querySelector('a') || {}).href || null])",
    )
    page.evaluate(
        "() => window.dispatchEvent(new CustomEvent('live-paper:claim',"
        " {detail: {id: 'fig:overview'}}))"
    )
    page.wait_for_selector("#lp-claim-panel .lp-claim-panel-value")
    title = page.inner_text("#lp-claim-panel .lp-claim-panel-value")
    page.close()
    # Assert
    assert (totals, rows, title.split(" — ")[0], errors) == (
        "6 claims · 2 citations",
        [
            ["Smith2020", "verified", "https://doi.org/10.1000/x1"],
            ["Doe2021", "suspect", None],
        ],
        "Figure 1",
        [],
    )
