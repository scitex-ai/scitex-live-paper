"""The one-file viewer with a supplement, opened from disk in Chromium.

The viewer is rendered from a synthetic two-PDF bundle (``_two_pdf_bundle``),
packed into ONE file and opened alone (``file://``). Checks: the Main /
Supplementary switch shows; each document carries the marks of the claims
printed in it; the viewer opens a supplement-only claim in the supplement;
the claim panel says where a claim is printed; nothing is requested but the
file and the blob: URLs made from it.

Skips cleanly when Playwright or a Chromium build is not available (the CI
browser leg sets ``LP_REQUIRE_BROWSER=1`` so it fails instead).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

from .._two_pdf_bundle import write_two_pdf_bundle

REQUIRE_BROWSER = os.environ.get("LP_REQUIRE_BROWSER") == "1"

if REQUIRE_BROWSER:
    from playwright import sync_api
else:
    sync_api = pytest.importorskip("playwright.sync_api")

#: Claim ids marked in the shown document, per page.
MARKS = """() => [...document.querySelectorAll('#live-paper-pdf-host .lp-page')].map((p) =>
  [...p.querySelectorAll('.lp-claim-anchor')].map((a) => a.dataset.claimId).sort())"""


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
    root = write_two_pdf_bundle(tmp_path / "bundle")
    render_viewer(bundle_module.load(root), tmp_path / "site")
    packed = pack_viewer(tmp_path / "site" / "viewer.html", tmp_path / "packed.html")
    alone = tmp_path / "mailed" / "viewer.html"
    alone.parent.mkdir()
    shutil.copyfile(packed.path, alone)
    return alone


def test_the_lone_file_switches_between_the_main_text_and_the_supplement(
    browser, lone_file
):
    # Arrange
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    errors: list[str] = []
    requests: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("request", lambda r: requests.append(r.url))
    pg.goto(lone_file.as_uri())
    pg.wait_for_selector(".lp-page canvas")
    main = pg.evaluate(MARKS)
    # Act
    pg.locator(".lp-document-switch button[data-document='supplementary']").click()
    pg.wait_for_function(
        "() => document.getElementById('live-paper-pdf-host').dataset.document === 'supplementary'"
    )
    supplement = pg.evaluate(MARKS)
    pg.locator('.lp-claim-anchor[data-claim-id="supp_only"]').click()
    pg.wait_for_selector("#lp-viewer-claim-panel:not([hidden])")
    printed = pg.locator("#lp-viewer-claim-panel dd").all_inner_texts()
    other = [
        u
        for u in requests
        if u != lone_file.as_uri() and not u.startswith(("data:", "blob:"))
    ]
    ctx.close()
    # Assert
    assert (main, supplement, "Supplementary, page 2" in printed, other, errors) == (
        [["main_only"], ["both"], []],
        [["both"], ["supp_only"], []],
        True,
        [],
        [],
    )


def test_the_lone_file_opens_a_supplement_claim_in_the_supplement(browser, lone_file):
    # Arrange
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.goto(lone_file.as_uri())
    pg.wait_for_selector(".lp-page canvas")
    # Act
    found = pg.evaluate("() => window.LivePaperViewer.goToClaim('supp_only')")
    shown = pg.evaluate("() => window.LivePaperViewer.shown")
    pressed = pg.locator(".lp-document-switch button[aria-pressed='true']").inner_text()
    ctx.close()
    # Assert
    assert (found, shown, pressed) == (True, "supplementary", "Supplementary")


@pytest.mark.parametrize(
    ("width", "height", "device"),
    [
        pytest.param(1_280, 800, {}, id="laptop-1280x800"),
        pytest.param(1_920, 1_080, {}, id="desktop-1920x1080"),
        pytest.param(
            390, 844, {"is_mobile": True, "has_touch": True}, id="phone-390x844"
        ),
    ],
)
def test_the_lone_file_fills_the_window_and_keeps_the_switch_in_view(
    browser, lone_file, width, height, device
):
    # Arrange
    ctx = browser.new_context(viewport={"width": width, "height": height}, **device)
    pg = ctx.new_page()
    pg.goto(lone_file.as_uri())
    pg.wait_for_selector(".lp-page canvas")
    pg.wait_for_timeout(300)
    fill = pg.evaluate(
        """() => { const pages = [...document.querySelectorAll('#live-paper-pdf-host .lp-page')]
            .map((p) => p.getBoundingClientRect());
          return { top: pages[0].top, bottom: Math.max(...pages.map((p) => p.bottom)) }; }"""
    )
    # Act: scroll the window to the end of the paper.
    pg.evaluate("() => window.scrollTo(0, document.scrollingElement.scrollHeight)")
    pg.wait_for_timeout(400)
    shown = pg.evaluate(
        """() => { const b = document.querySelector('.lp-document-switch button[data-document="supplementary"]');
          const r = b.getBoundingClientRect();
          const hit = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
          return { inView: r.top >= 0 && r.bottom <= innerHeight, hit: hit === b }; }"""
    )
    pg.locator(".lp-document-switch button[data-document='supplementary']").click()
    pg.wait_for_function(
        "() => document.getElementById('live-paper-pdf-host').dataset.document === 'supplementary'"
    )
    ctx.close()
    # Assert: the paper starts near the top and runs past the bottom of the
    # window; scrolled to the end, the switch is still in view and on top.
    assert (
        fill["top"] < 0.25 * height,
        fill["bottom"] >= height,
        shown,
    ) == (True, True, {"inView": True, "hit": True}), fill


def test_the_lone_file_on_a_phone_gives_the_paper_the_screen(browser, lone_file):
    # Arrange
    ctx = browser.new_context(
        viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
    )
    pg = ctx.new_page()
    # Act
    pg.goto(lone_file.as_uri())
    pg.wait_for_selector(".lp-page canvas")
    pg.wait_for_timeout(400)
    seen = pg.evaluate(
        """() => { const page = document.querySelector('#live-paper-pdf-host .lp-page').getBoundingClientRect();
          const covered = (sel) => { const e = document.querySelector(sel);
            return !!e && !e.hidden && getComputedStyle(e).display !== 'none'
              && !e.hasAttribute('data-collapsed') && e.getBoundingClientRect().width > 0; };
          return { layoutWidth: innerWidth, pageWidth: page.width,
                   claimsOpen: covered('#lp-viewer-claim-panel') || document.body.classList.contains('lp-viewer-panel-open'),
                   railOpen: covered('.lp-viewer-nav') }; }"""
    )
    ctx.close()
    # Assert: laid out at the phone's own width (not a zoomed-out desktop page),
    # the page takes most of it, and neither side pane covers the paper at first.
    assert (
        seen["layoutWidth"],
        seen["pageWidth"] >= 0.8 * 390,
        seen["claimsOpen"],
        seen["railOpen"],
    ) == (390, True, False, False), seen
