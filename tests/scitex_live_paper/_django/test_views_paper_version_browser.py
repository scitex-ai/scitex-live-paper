"""The hub reader shows the paper's version beside the paper's name (real Chromium).

A real mounted Django server and the real reader: the host's
``paper-version/2`` record shows after the project picker in the SDK
header's project slot, in the evidence pane, and, for an older snapshot,
the "older version; latest is X" note links to the latest.

Screenshots go to ``LP_SCREENSHOT_DIR`` when it is set.
"""

from __future__ import annotations

import dataclasses
import threading
from wsgiref.simple_server import make_server

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .handlers.test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .handlers.test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401
from .handlers.test_pdf_reader_pages_browser import _reader, _shot

RECORD = {
    "schema": "paper-version/2",
    "tag": "v1.1.0",
    "changes": 0,
    "commit": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    "date": "2026-12-01T10:00:00+09:00",
    "latest": {"label": "v1.2.0", "url": "/mounted/paper/?project=alice"},
}
IN_SLOT = ".stx-app-header__slot--project-selector [data-lp-paper-version]"


def test_the_version_label_names_the_readers_own_day(
    mounted_browser,  # noqa: F811
    evidence_host,  # noqa: F811
):
    # Arrange: committed at 15:12 UTC, which is the next day in Tokyo.
    evidence_host.contexts["alice"] = dataclasses.replace(
        evidence_host.contexts["alice"], paper_version={**RECORD, "latest": None, "date": "2026-12-24T15:12:00+00:00"}
    )
    # Act
    with _reader(mounted_browser, 1_440, 900, timezone_id="Asia/Tokyo") as page:
        page.locator(IN_SLOT).wait_for(state="visible")
        _shot(page, "paper-version-local-day")
        shown = [page.locator(place).first.inner_text().strip().rpartition(" · ")[2]
                 for place in (IN_SLOT, ".lp-panel-paper-version", "#live-paper-stage-notice")]
    # Assert
    assert shown == ["2026-12-25"] * 3


def test_the_list_of_versions_names_the_readers_own_days(
    mounted_browser,  # noqa: F811
    evidence_host,  # noqa: F811
):
    # Arrange
    tags = [{"name": "v1.1.0", "date": "2026-12-24T15:12:00+00:00"}, {"name": "v1.0.0", "date": "2026-11-02"}]
    evidence_host.contexts["alice"] = dataclasses.replace(
        evidence_host.contexts["alice"], paper_version={**RECORD, "latest": None, "tags": tags}
    )
    # Act
    with _reader(mounted_browser, 1_440, 900, timezone_id="Asia/Tokyo") as page:
        page.locator(IN_SLOT).wait_for(state="visible")
        shown = page.locator(".lp-stage-versions time").all_text_contents()
    # Assert
    assert shown == ["2026-12-25", "2026-11-02"]


def test_the_reader_shows_the_paper_version_and_the_latest(
    mounted_browser,  # noqa: F811
    evidence_host,  # noqa: F811
):
    # Arrange
    host = evidence_host
    host.contexts["alice"] = dataclasses.replace(
        host.contexts["alice"], paper_version=RECORD
    )
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    ctx = mounted_browser.new_context(
        viewport={"width": 1280, "height": 800},
        timezone_id="Asia/Tokyo",  # RECORD's own zone: the label names the reader's day
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    # Act
    try:
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice")
        page.locator(IN_SLOT).wait_for(state="visible", timeout=15_000)
        page.wait_for_selector("#live-paper-pdf .stx-pdf-page canvas")
        _shot(page, "paper-version-hub-reader")
        seen = (
            page.locator(IN_SLOT).inner_text().strip(),
            page.locator("#live-paper-older-version").inner_text().strip(),
            page.locator("#live-paper-older-version a").get_attribute("href"),
            errors,
        )
    finally:
        ctx.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()
    # Assert
    assert seen == (
        "v1.1.0 · 2026-12-01",
        "Older version; latest is v1.2.0",
        "/mounted/paper/?project=alice",
        [],
    )
