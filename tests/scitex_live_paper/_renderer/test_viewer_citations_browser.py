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

import json
import os
import sys
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright import sync_api
else:
    sync_api = pytest.importorskip("playwright.sync_api")

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from _reference_provider import ref_bundle, ref_project, ref_report  # noqa: F401
from test_viewer_figure_names_and_citations import figure_site  # noqa: F401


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


def test_viewer_without_evidence_shows_a_figure_claim_without_tex(
    browser,
    ref_bundle,
    tmp_path,
):
    """Without an evidence report the viewer's panel shows claims.json's
    fields; a figure claim's value read `\\ref{fig:...}` there too."""
    # Arrange
    claims = json.loads((ref_bundle / "claims.json").read_text())
    claims.append(
        {
            "claim_id": "fig:two_runs",
            "file_path": "paper/fig.tex",
            "claim_type": "figure",
            "line_number": 1,
            "claim_value": "\\ref{fig:two_runs}",
        }
    )
    (ref_bundle / "claims.json").write_text(json.dumps(claims))
    viewer = render_viewer(bundle_module.load(ref_bundle), tmp_path / "site")
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(pack_viewer(viewer.viewer_html, tmp_path / "one.html").path.as_uri())
    page.wait_for_selector(".lp-page canvas")
    # Act
    page.evaluate(
        "() => window.dispatchEvent(new CustomEvent('live-paper:claim',"
        " {detail: {id: 'fig:two_runs'}}))"
    )
    page.wait_for_selector("#lp-viewer-claim-panel:not([hidden]) dd")
    shown = page.inner_text("#lp-viewer-claim-panel")
    page.close()
    # Assert
    assert ("Figure (two runs)" in shown, "\\ref" in shown) == (True, False)
