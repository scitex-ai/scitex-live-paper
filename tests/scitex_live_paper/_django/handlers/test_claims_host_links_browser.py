"""The Selected claim pane links project files to the host, in Chromium.

A real mounted Django server and the real reader. The claim's source and
location open the host's file page in a new tab when the host links files,
and stay plain text otherwise.
"""

from __future__ import annotations

import threading
from wsgiref.simple_server import make_server

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

SOURCE = "scripts/03_analyze.py"
CLAIM = "claim_a1b2c3d4e5f6"


def _selected_claim_source(host, browser):
    root = host.roots["alice"]
    (root / "scripts").mkdir(exist_ok=True)
    (root / SOURCE).write_text("print('analysis')\n")
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    context = browser.new_context(
        viewport={"width": 1_440, "height": 850},
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    try:
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice")
        inspector = page.get_by_role("complementary", name="Claim evidence")
        inspector.locator(".scitex-rich-pdf-feed").get_by_role(
            "button", name=CLAIM, exact=True
        ).click()
        detail = inspector.get_by_role("region", name="Claim detail")
        detail.locator(".lp-claim-more > summary").click()
        source = detail.locator(".lp-claim-detail-provenance li", has_text="source:")
        source.wait_for()
        link = source.locator("a")
        if link.count() == 0:
            return None
        return (
            link.get_attribute("href"),
            link.get_attribute("target"),
            link.inner_text(),
        )
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def test_selected_claim_source_opens_the_host_file_page(evidence_host, mounted_browser):
    # Arrange
    evidence_host.navigation["alice"] = lambda path: {
        "file": "/alice/demo/blob/" + path.as_posix(),
        "folder": "/alice/demo/",
    }
    # Act
    observed = _selected_claim_source(evidence_host, mounted_browser)
    # Assert
    assert observed == ("/alice/demo/blob/" + SOURCE, "_blank", SOURCE.rsplit("/", 1)[-1])


def test_selected_claim_source_stays_plain_text_without_host_links(evidence_host, mounted_browser):
    # Arrange
    # (the host sets no live_paper_evidence_links)
    # Act
    observed = _selected_claim_source(evidence_host, mounted_browser)
    # Assert
    assert observed is None
