"""Claim-type tabs carry verified/total per kind; the Key shows the attribution.

A real mounted Django server and the real reader at phone width (no mocks).
The tabs of the claims pane read "All (v/t)", "Values (v/t)", ... where v is
the claims of that kind in the Key's verified state (the same grouping as the
summary banner) and t all claims of that kind; kinds with no claims are not
offered. At phone width every tab is visible without scrolling the row. The toolbar Key
ends with the bundle's attribution line and its icon.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from wsgiref.simple_server import make_server

import pytest
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import evidence_host, with_files  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

ATTRIBUTION = {
    "text": "Provenance marks provided by Tool v1.2.3",
    "url": "https://example.org/tool",
    "icon": "data:image/svg+xml;base64,"
    "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMCAx"
    "MCI+PGNpcmNsZSBjeD0iNSIgY3k9IjUiIHI9IjQiIGZpbGw9IiMxYTJhNDAiLz48L3N2Zz4=",
}


def _prepare(host):
    root = host.roots["alice"]
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    template = dict(claims["claims"][0], status="verified")

    def claim(claim_id, top, **fields):
        anchor = {"page": 1, "bbox": [50, top, 120, top + 20]}
        return dict(template, claim_id=claim_id, anchor=anchor, **fields)

    claims["claims"] = [
        claim("v1", 700, claim_type="value"),
        claim("v2", 650, claim_type="value"),
        claim("v3", 620, claim_type="value", status="mismatch"),
        claim("s1", 600, claim_type="statistic", status="registered"),
        claim("t1", 550, claim_type="text"),
        # Verified, but its chain passes a hand-declared step: not "verified".
        claim("x1", 500, claim_type="value", display_group="exception"),
    ]
    claims["display_groups"] = {"registered": "suspect", "mismatch": "failed"}
    claims["legend"] = {
        "statuses": [{"status": "verified", "label": "verified — matches its source"}],
        "attribution": ATTRIBUTION,
    }
    registry.write_text(json.dumps(claims))
    with_files(host)


def _observe(browser):
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=2,
        is_mobile=True,
        has_touch=True,
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    shots = os.environ.get("LP_SCREENSHOT_DIR")
    tag = os.environ.get("LP_SCREENSHOT_TAG", "")
    try:
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice")
        page.locator(
            "#live-paper-trace-status .lp-claim-summary-state"
        ).first.wait_for(state="attached")
        page.wait_for_function("document.getElementById('live-paper-root')._livePaperLiveStatus")
        page.locator(".lp-reader-evidence-toggle").click()
        key = page.locator("#lp-all-claims-panel .lp-claim-legend")
        key.locator("summary").click()
        if shots:
            Path(shots).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(Path(shots) / f"key-phone{tag}.png"))
        attribution = key.locator(".lp-claim-legend-attribution")
        observed = {
            "attribution": attribution.inner_text() if attribution.count() else None,
            "icon": attribution.locator(".lp-claim-legend-attribution-icon").count() if attribution.count() else 0,
        }
        key.locator("summary").click()
        tabs = page.locator(".lp-claim-type-tabs")
        tabs.locator("#lp-claim-type-all").wait_for()
        page.locator(".lp-claim-filters:not([hidden])").wait_for()
        if shots:
            page.screenshot(path=str(Path(shots) / f"claim-tabs-phone{tag}.png"))
        visible = tabs.locator("[role='tab']:not([hidden])")
        observed["tabs"] = [" ".join(t.split()) for t in visible.all_inner_texts()]
        observed["fits"] = tabs.evaluate(
            "node => node.scrollWidth <= node.clientWidth + 1"
            " && node.getBoundingClientRect().right <= innerWidth"
        )
        return observed
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


@pytest.fixture
def observed(evidence_host, mounted_browser):
    _prepare(evidence_host)
    return _observe(mounted_browser)


def test_tabs_show_verified_over_total_per_kind(observed):
    # Arrange
    # Act
    tabs = observed["tabs"]
    # Assert: Values: v1, v2 verified; v3 failed; x1 exception.
    assert tabs == [
        "All (3/6)",
        "Sentences (1/1)",
        "Values (2/4)",
        "Statistics (0/1)",
        "Tables (0/0)",
        "Figures (0/0)",
        "Citations (0/0)",
        "Other (0/0)",
    ]


def test_tab_row_stays_inside_a_phone_screen(observed):
    # Arrange
    # Act
    fits = observed["fits"]
    # Assert
    assert fits


def test_key_ends_with_the_attribution_line(observed):
    # Arrange
    # Act
    text = observed["attribution"]
    # Assert
    assert text == ATTRIBUTION["text"]


def test_attribution_line_shows_its_icon(observed):
    # Arrange
    # Act
    icons = observed["icon"]
    # Assert
    assert icons == 1
