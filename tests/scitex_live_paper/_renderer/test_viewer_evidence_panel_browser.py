"""The viewer's claim panel is the web reader's evidence panel (real browser).

WHY THIS FILE EXISTS. The one-file viewer opened a short list of claim
fields, while the hub reader shows the evidence panel: state, stated vs
source value, where the evidence broke and the minimal evidence graph. With
an evidence report, the viewer now embeds the review packet and the shared
panel script (paper-panel.js + graph-figure.js), so the downloaded file
looks like the web version.

The site is rendered from a REAL provider's report (``_reference_provider``),
the viewer packed into ONE file, copied alone into an empty directory and
opened from disk. A claim event (what an anchor click dispatches) opens the
panel. Skips cleanly without Playwright/Chromium (the CI browser leg sets
``LP_REQUIRE_BROWSER=1``).
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper.evidence import iter_entries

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


def test_the_one_file_viewer_opens_the_evidence_panel(browser, ref_site, tmp_path):
    # Arrange
    out, _result, packet = ref_site
    entry = next(e for e in iter_entries(packet) if e.get("graph"))
    packed = pack_viewer(out / "viewer.html", tmp_path / "packed.html")
    alone = tmp_path / "mailed" / "viewer.html"
    alone.parent.mkdir()
    shutil.copyfile(packed.path, alone)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errors: list[str] = []
    requests: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("request", lambda r: requests.append(r.url))
    # Act
    pg.goto(alone.as_uri())
    pg.wait_for_selector(".lp-page canvas")
    pg.evaluate(
        "id => window.dispatchEvent(new CustomEvent('live-paper:claim', {detail: {id}}))",
        entry["claim_id"],
    )
    pg.wait_for_selector("#lp-claim-panel:not([hidden])")
    observed = {
        "support": pg.get_attribute("#lp-claim-panel", "data-support"),
        "graph": pg.locator("#lp-claim-panel .lp-claim-graph").count() > 0,
        "full_graph_link": pg.locator("#lp-claim-panel .lp-graph-page-link").count(),
        "errors": errors,
        "other_requests": [
            u
            for u in requests
            if u != alone.as_uri() and not u.startswith(("data:", "blob:"))
        ],
    }
    ctx.close()
    # Assert
    assert observed == {
        "support": entry["state"],
        "graph": True,
        "full_graph_link": 0,
        "errors": [],
        "other_requests": [],
    }


def test_the_claims_pane_is_open_from_the_start_and_returns_to_the_list(
    browser, ref_site, tmp_path
):
    """The hub reader shows its claims pane beside the pages from the start;
    the viewer opened it only on an anchor click, so the right side looked
    missing. It now lists every claim on load; a claim opens its evidence and
    "All claims" goes back; closing leaves a tab that reopens it."""
    # Arrange
    out, _result, packet = ref_site
    entries = list(iter_entries(packet))
    packed = pack_viewer(out / "viewer.html", tmp_path / "packed.html")
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    # Act
    pg.goto(packed.path.as_uri())
    pg.wait_for_selector(".lp-viewer-claims-list button")
    listed = pg.locator(".lp-viewer-claims-list button").count()
    raw_latex = pg.evaluate(
        "() => [...document.querySelectorAll('.lp-viewer-claims-text')]"
        ".filter((e) => e.textContent.includes('\\\\')).length"
    )
    pg.locator(".lp-viewer-claims-list button").first.click()
    pg.wait_for_selector(".lp-viewer-claims-back")
    pg.click(".lp-viewer-claims-back")
    back = pg.locator(".lp-viewer-claims-list").count()
    pg.click(".lp-claim-panel-close")
    observed = {
        "listed_every_claim": listed == len(entries),
        "no_raw_latex_in_list": raw_latex == 0,
        "back_to_list": back,
        "closed_with_tab": (pg.is_hidden("#lp-claim-panel"), pg.is_visible(".lp-viewer-claims-tab")),
        "errors": errors,
    }
    ctx.close()
    # Assert
    assert observed == {
        "listed_every_claim": True,
        "no_raw_latex_in_list": True,
        "back_to_list": 1,
        "closed_with_tab": (True, True),
        "errors": [],
    }


def test_the_one_file_viewer_has_the_pages_and_bookmarks_rail(browser, ref_site, tmp_path):
    """The hub reader's left rail (page thumbnails, PDF bookmarks) is in the
    static and one-file viewer too; the operator missed it."""
    # Arrange
    out, _result, _packet = ref_site
    packed = pack_viewer(out / "viewer.html", tmp_path / "packed.html")
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    # Act
    pg.goto(packed.path.as_uri())
    pg.wait_for_selector(".lp-viewer-nav-pages button")
    pages = pg.locator(".lp-page").count()
    thumbs = pg.locator(".lp-viewer-nav-pages button").count()
    pg.locator(".lp-viewer-nav-tabs button", has_text="Bookmarks").click()
    pg.wait_for_function(
        "!document.querySelector('.lp-viewer-nav-marks').textContent.startsWith('Loading')"
    )
    # Neither side pane covers the header row (title at its left, its right end).
    header_clear = pg.evaluate(
        """() => {
          const h = document.querySelector('[data-stx-app-header]');
          const r = h.getBoundingClientRect();
          const y = r.top + r.height / 2;
          return [r.left + 4, r.right - 4].every(
            (x) => h.contains(document.elementFromPoint(x, y)));
        }"""
    )
    observed = {
        "header_clear": header_clear,
        "rail": pg.is_visible("#lp-viewer-nav"),
        "one_thumbnail_per_page": thumbs == pages and pages > 0,
        "bookmarks_shown": pg.is_visible(".lp-viewer-nav-marks"),
        "errors": errors,
    }
    ctx.close()
    # Assert
    assert observed == {
        "header_clear": True,
        "rail": True,
        "one_thumbnail_per_page": True,
        "bookmarks_shown": True,
        "errors": [],
    }


def test_on_a_phone_the_folded_rail_covers_nothing_of_the_paper(browser, ref_site, tmp_path):
    # Arrange
    out, _result, _packet = ref_site
    packed = pack_viewer(out / "viewer.html", tmp_path / "phone.html")
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    pg = ctx.new_page()
    pg.goto(packed.path.as_uri())
    pg.wait_for_selector(".lp-viewer-nav[data-collapsed]")
    # Act: what the folded list still shows, and where it lies over the paper's column.
    observed = pg.evaluate(
        """() => {
          const rail = document.querySelector('.lp-viewer-nav');
          const box = rail.getBoundingClientRect();
          const shown = [...rail.querySelectorAll('button')].filter((b) => b.offsetParent || b.getClientRects().length);
          const shell = document.querySelector('.live-paper-viewer-shell');
          const under = [...shell.children].filter((e) => {
            const r = e.getBoundingClientRect();
            return r.width && r.left < box.right && r.top < box.bottom && r.bottom > box.top;
          });
          return { buttons: shown.length, under: under.map((e) => e.className || e.tagName) };
        }"""
    )
    ctx.close()
    # Assert
    assert observed == {"buttons": 1, "under": []}


def test_without_evidence_the_viewer_keeps_the_claim_fields_panel(ref_site, ref_bundle):
    # Arrange
    from scitex_live_paper import bundle as bundle_module
    from scitex_live_paper._renderer.viewer import render_viewer

    out, _result, _packet = ref_site
    # Act
    html = render_viewer(bundle_module.load(ref_bundle), out / "plain").viewer_html.read_text(
        encoding="utf-8"
    )
    # Assert
    assert ('id="lp-viewer-claim-panel"' in html, 'id="lp-claims-data"' in html) == (
        True,
        False,
    )


# EOF
