"""The reader's claim pane and list show the provider's evidence, in Chromium.

A real mounted Django server and the real reader over a real evidence report
(no mocks): a `#claim-<id>` deep link opens the claim; the pane shows its
verdict as one sentence above its graph, with its reading-order position,
stated vs source value and the checks in one collapsed Details; Next moves along the reading order and updates the deep link;
the list shows each claim's evidence state, needing inspection first; the
banner counts claims per Key state (the registry status) and per kind.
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


def _prepare(host):
    root = host.roots["alice"]
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    template = dict(claims["claims"][0], claim_type="value")
    # Registry order is NOT reading order: "later" sits lower on page 1.
    claims["claims"] = [
        dict(
            template, claim_id="later", anchor={"page": 1, "bbox": [50, 100, 90, 120]}
        ),
        dict(
            template,
            claim_id="value",
            status="mismatch",
            anchor={"page": 1, "bbox": [50, 600, 90, 620]},
        ),
    ]
    registry.write_text(json.dumps(claims))
    report = host.reports["alice"]
    report["claims"][0]["details"] = [
        "Source file hash matches",
        "value[stated]: 20 vs source 21",
    ]
    report["claims"][0]["provider_status"] = {"name": "MISMATCH", "code": 2}
    report["claims"].append(
        {
            "claim_id": "later",
            "location": {"file": "paper.tex", "line": 1},
            "state": "supported",
            "reason": "Value and sources check out",
            "stated_value": 5,
            "source": {"file": "result.json", "locator": "/n", "value": 5},
            "graph": {
                "nodes": [{"id": "c", "kind": "claim", "label": "later"}],
                "edges": [],
            },
        }
    )


def _observe(host, browser):
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    context = browser.new_context(
        viewport={"width": 1_440, "height": 900},
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    try:
        page = context.new_page()
        page.goto(
            f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice#claim-value"
        )
        inspector = page.get_by_role("complementary", name="Claim evidence")
        pane = inspector.get_by_role("region", name="Claim detail")
        summary = pane.get_by_role("region", name="Evidence assessment")
        summary.wait_for()
        graph = pane.locator(".lp-claim-dag")
        details = pane.locator(".lp-claim-more")
        verdict_first = summary.bounding_box()["y"] < graph.bounding_box()["y"]
        initially_collapsed = details.get_attribute("open") is None
        details.locator("summary").click()
        opened = {
            "claim": pane.get_attribute("data-claim-id"),
            "verdict_first": verdict_first,
            "initially_collapsed": initially_collapsed,
            "close_button": pane.get_by_role("button", name="Close", exact=True).count(),
            "state": summary.locator(".lp-evidence-state").get_attribute("data-status"),
            "position": details.locator(".lp-claim-position").inner_text(),
            "verdict": summary.locator(".lp-evidence-state").inner_text(),
            "values": details.locator(".lp-claim-values dd").all_inner_texts(),
            "checks": details.get_by_role("list", name="Provider checks")
            .locator("li")
            .all_inner_texts(),
            "previous_enabled": summary.get_by_role(
                "button", name="← Previous claim"
            ).is_enabled(),
        }
        summary.get_by_role("button", name="Next claim →").click()
        page.wait_for_function(
            "document.querySelector('.lp-claim-detail')?.dataset.claimId === 'later'"
        )
        moved = {
            "hash": page.evaluate("location.hash"),
            "position": pane.locator(".lp-claim-position").text_content(),
            "next_inspection": pane.locator(".lp-next-inspection").get_attribute(
                "data-target-claim"
            ),
        }
        screenshots = os.environ.get("LP_SCREENSHOT_DIR")
        if screenshots:
            Path(screenshots).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(Path(screenshots) / "claim-evidence-pane.png"))
        page.keyboard.press("Escape")
        inspector.get_by_role("tab", name="All claims", exact=False, selected=True).wait_for()
        pane.wait_for(state="detached")
        rows = inspector.locator(".scitex-rich-pdf-feed .lp-claim")
        listed = [
            (
                row.get_attribute("data-claim-id"),
                row.locator(".lp-claim-status").get_attribute("data-status"),
            )
            for row in rows.all()
        ]
        banner = inspector.locator("#lp-all-claims-panel #live-paper-trace-status")
        chips = (
            banner.get_by_role("group", name="Claims by status")
            .locator(".lp-claim-summary-state")
            .all_inner_texts(),
            banner.get_by_role("group", name="Claims by kind").inner_text(),
            banner.locator(".lp-trace-summary").inner_text(),
            page.request.get(
                banner.locator(".lp-trace-summary").evaluate("link => link.href")
            ).headers["content-type"],
        )
        return opened, moved, listed, chips
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def test_claim_pane_and_list_show_the_providers_evidence(
    evidence_host, mounted_browser
):
    # Arrange
    _prepare(evidence_host)
    with_files(evidence_host)
    # Act
    observed = _observe(evidence_host, mounted_browser)
    # Assert
    assert observed == (
        {
            "claim": "value",
            "verdict_first": True,
            "initially_collapsed": True,
            "close_button": 0,
            "state": "not_supported",
            "position": "Claim 1 of 2 in reading order · 1 of 1 needing inspection",
            "verdict": "✗ Not supported: Recorded source value differs",
            "values": [
                "20",
                "21 ≠ differs from the stated value",
                "result.json",
                "/value",
                "paper.tex:1",
                "MISMATCH (2)",
            ],
            "checks": ["Source file hash matches", "value[stated]: 20 vs source 21"],
            "previous_enabled": False,
        },
        {
            "hash": "#claim-later",
            "position": "Claim 2 of 2 in reading order · 1 need inspection",
            "next_inspection": "value",
        },
        [("value", "not_supported"), ("later", "supported")],
        (
            ["Verified (1/2)", "Suspect (0/2)", "Failed (1/2)", "Exception (0/2)"],
            "Values 2",
            "Recorded-test-evidence calculation traces",
            "text/plain; charset=utf-8",
        ),
    )


def test_the_pane_names_the_place_in_the_source_in_plain_words(
    evidence_host, mounted_browser  # noqa: F811
):
    # Arrange: the place as a provider records it.
    _prepare(evidence_host)
    evidence_host.reports["alice"]["claims"][0]["source"]["locator"] = {"value": {"pointer": "/n_rows"}}
    # Act
    opened, *_ = _observe(evidence_host, mounted_browser)
    # Assert
    assert opened["values"][3] == "/n_rows"
