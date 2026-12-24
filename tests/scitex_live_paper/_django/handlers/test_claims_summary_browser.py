"""The claim summary counts claims in the Key's four states, in Chromium.

A real mounted Django server and the real reader at phone width (no mocks):
the banner lists Verified / Suspect / Failed / Exception as `(n/total)` in the
Key's order, coloured with the bundle legend's own palette, then one count per
claim kind present; a claim the registry resolved to `exception` counts (and
is marked on the PDF) as an exception although its raw status is verified.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from wsgiref.simple_server import make_server

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import evidence_host, with_files  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

#: The bundle's legend colours (claims.json `display_palette`), not the defaults.
PALETTE = {
    "verified": "116611",
    "suspect": "aa7700",
    "failed": "bb1122",
    "exception": "5522aa",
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
        claim("s1", 600, claim_type="statistic", status="registered"),
        claim("t1", 550, claim_type="text", status="mismatch"),
        # Verified, but its chain passes a hand-declared step.
        claim("x1", 500, claim_type="value", display_group="exception"),
    ]
    claims["display_palette"] = PALETTE
    claims["display_groups"] = {"registered": "suspect", "mismatch": "failed"}
    claims["legend"] = {
        "statuses": [
            {
                "status": group,
                "color": color,
                "label": f"{group} — meaning",
                "meaning": f"what {group} means",
            }
            for group, color in PALETTE.items()
        ]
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
    try:
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice")
        banner = page.locator("#lp-all-claims-panel #live-paper-trace-status")
        banner.wait_for(state="attached")
        toggle = page.get_by_role("button", name="Claim evidence")
        toggle.wait_for()
        banner.wait_for(state="hidden")
        toggle.click()
        states = banner.get_by_role("group", name="Claims by status")
        states.wait_for()
        page.wait_for_function("document.getElementById('live-paper-root')._livePaperLiveStatus")
        chips = states.locator(".lp-claim-summary-state")
        observed = {
            "states": chips.all_inner_texts(),
            "tooltips": [chip.get_attribute("title") for chip in chips.all()],
            "borders": chips.evaluate_all(
                "chips => chips.map((chip) => getComputedStyle(chip).borderTopColor)"
            ),
            "kinds": banner.get_by_role("group", name="Claims by kind").inner_text(),
            "fits": banner.evaluate(
                "node => node.scrollWidth <= node.clientWidth"
                " && node.getBoundingClientRect().right <= innerWidth"
            ),
        }
        page.locator('[data-overlay-id="x1"]').wait_for(state="attached")
        observed["exception_mark"] = page.locator(
            '[data-overlay-id="x1"]'
        ).get_attribute("data-status")
        screenshots = os.environ.get("LP_SCREENSHOT_DIR")
        if screenshots:
            Path(screenshots).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(Path(screenshots) / "claim-summary-phone.png"))
        return observed
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def test_the_summary_counts_claims_per_key_state_and_kind(
    evidence_host, mounted_browser
):
    # Arrange
    _prepare(evidence_host)
    # Act
    observed = _observe(mounted_browser)
    # Assert
    assert observed == {
        "states": [
            "Verified (2/5)",
            "Suspect (1/5)",
            "Failed (1/5)",
            "Exception (1/5)",
        ],
        "tooltips": [f"what {group} means" for group in PALETTE],
        "borders": [
            "rgb(17, 102, 17)",
            "rgb(170, 119, 0)",
            "rgb(187, 17, 34)",
            "rgb(85, 34, 170)",
        ],
        "kinds": "Sentences 1 · Values 3 · Statistics 1",
        "fits": True,
        "exception_mark": "exception",
    }
