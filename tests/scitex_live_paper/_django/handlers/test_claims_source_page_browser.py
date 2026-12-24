"""From a chosen number to the app's page of it, in Chromium: one plain link beside the evidence.

A real mounted Django server and the real reader, as in ``test_claims_host_links_browser``.
"""

from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from wsgiref.simple_server import make_server

import pytest
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test__source_page import BAD, GOOD, _links
from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

CLAIM = "claim_a1b2c3d4e5f6"
MODULE = "/static/live_paper/js/source-page.js"
DESK, PHONE = {"width": 1440, "height": 900}, {"width": 390, "height": 844}


def _state(host, value):
    path = next(p for p in host.roots["alice"].rglob("claims.json") if CLAIM in p.read_text())
    stored = json.loads(path.read_text())
    claims = stored["claims"] if isinstance(stored, dict) else stored
    claims = list(claims.values()) if isinstance(claims, dict) else claims
    next(c for c in claims if c["claim_id"] == CLAIM)["source_page"] = value
    path.write_text(json.dumps(stored))
    host.navigation["alice"] = _links


@contextmanager
def _reader(browser, viewport=DESK):
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    context = browser.new_context(
        viewport=viewport, locale="ja-JP", color_scheme="light", extra_http_headers={"Authorization": "Bearer alice"}
    )
    try:
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice")
        yield page
    finally:
        context.close()
        server.shutdown()
        server.server_close()
        worker.join()


def _choose(page):
    # Dispatched to the row itself: on a phone the list lies in a closed sheet.
    row = page.locator(".scitex-rich-pdf-feed button", has_text=CLAIM).first
    row.wait_for(state="attached")
    row.dispatch_event("click")
    detail = page.locator(".lp-claim-detail")
    detail.wait_for(state="attached")
    return detail


@pytest.mark.parametrize("viewport", [DESK, PHONE], ids=["desk", "phone"])
def test_the_link_leads_to_the_app_and_names_it(evidence_host, mounted_browser, viewport):  # noqa: F811
    # Arrange
    _state(evidence_host, {"url": GOOD, "label": "元の用紙を見る"})
    # Act
    with _reader(mounted_browser, viewport) as page:
        box = _choose(page).locator(".lp-source-page")
        box.wait_for(state="attached")
        link = box.locator("a")
        found = (
            link.inner_text(),
            link.evaluate("a => a.pathname + a.search + a.hash"),
            link.evaluate("a => a.origin === location.origin"),
            link.get_attribute("target"),
            "noopener" in link.get_attribute("rel"),
            "seri" in box.locator("p").inner_text(),
            page.evaluate("() => document.documentElement.scrollWidth <= innerWidth"),
        )
    # Assert
    assert found == ("元の用紙を見る", GOOD, True, "_blank", True, True, True)


def test_the_link_stands_outside_the_assessment_and_fetches_nothing(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _state(evidence_host, {"url": GOOD})
    asked = []
    # Act
    with _reader(mounted_browser) as page:
        page.on("request", lambda request: asked.append(request.url))
        box = _choose(page).locator(".lp-source-page")
        box.wait_for(state="attached")
        page.wait_for_load_state("networkidle")
        inside = box.evaluate("b => !!b.closest('.lp-evidence-summary, .lp-claim-checks, .lp-claim-status')")
        marks = box.evaluate("b => b.querySelectorAll('[data-status], [data-group], svg').length + (/[✓✔]/.test(b.textContent) ? 1 : 0)")
    # Assert
    assert (inside, marks, [url for url in asked if "/apps/seri" in url]) == (False, 0, [])


def test_a_claim_without_such_a_page_looks_as_before(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    evidence_host.navigation["alice"] = _links
    # Act
    with _reader(mounted_browser) as page:
        found = _choose(page).locator(".lp-source-page").count()
    # Assert
    assert found == 0


def test_the_browser_refuses_what_the_server_would_have_let_through(evidence_host, mounted_browser):  # noqa: F811
    """The page trusts no answer: every bad address handed to it directly shows no link."""
    # Arrange
    script = """async ([module, urls]) => {
        const { sourcePageElement } = await import(module);
        return urls.filter((url) => sourcePageElement(document, { url, label: "x" }) !== null);
    }"""
    # Act
    with _reader(mounted_browser) as page:
        shown = page.evaluate(script, [MODULE, [GOOD, *BAD[:-4], *BAD[-3:]]])
    # Assert
    assert shown == [GOOD]


def test_a_base_element_of_another_site_does_not_turn_the_link(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    script = """async ([module, url]) => {
        const { sourcePageElement } = await import(module);
        const base = document.createElement("base");
        base.href = "https://elsewhere.example/";
        document.head.prepend(base);
        const link = sourcePageElement(document, { url }).querySelector("a");
        return link.origin === location.origin;
    }"""
    # Act
    with _reader(mounted_browser) as page:
        own_site = page.evaluate(script, [MODULE, GOOD])
    # Assert
    assert own_site is True
