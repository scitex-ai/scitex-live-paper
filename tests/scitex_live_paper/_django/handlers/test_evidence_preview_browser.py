"""A claim that cites a PDF page opens that whole page beside its value, in Chromium."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import threading
from contextlib import contextmanager
from pathlib import Path
from wsgiref.simple_server import make_server

import pymupdf
import pytest
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import draw, evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "rich-provider.pdf"


def _release(scanned: bool) -> bytes:
    """Two pages; the cited second page holds its number as text or as an image."""
    with pymupdf.open() as source:
        source.new_page()
        source.new_page().insert_text((72, 120), "Job ratio 1.20", fontsize=32)
        if not scanned:
            return source.tobytes()
        with pymupdf.open() as scan:
            for page in source:
                sheet = scan.new_page()
                sheet.insert_image(sheet.rect, pixmap=page.get_pixmap(dpi=150))
            return scan.tobytes()


@contextmanager
def _host_with_input(host, name, content, locator):
    """The mounted reader of a paper whose value comes from the file *name*."""
    root = host.roots["alice"]
    shutil.copyfile(FIXTURE, root / "manuscript.pdf")
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"] = [dict(claims["claims"][0], claim_id="value", claim_type="value")]
    registry.write_text(json.dumps(claims))
    (root / "pdf-anchors.json").write_text(
        json.dumps(
            {
                "pdf_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
                "anchors": {"value": {"page": 1, "bbox": [50, 200, 100, 220]}},
            }
        )
    )
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(content)
    claim = host.reports["alice"]["claims"][0]
    claim["source"] = {"file": name, "locator": locator}
    graph = claim["graph"]
    graph["nodes"].append(
        {
            "id": "release",
            "kind": "input",
            "label": name,
            "hash": hashlib.sha256(content).hexdigest(),
        }
    )
    graph["edges"].append({"source": "release", "target": "output"})
    graph["rendering"] = draw(graph["nodes"])
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/mounted/paper/"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(params=[True, False], ids=["scanned", "text"])
def cited_release(request, evidence_host):  # noqa: F811
    with _host_with_input(
        evidence_host, "release.pdf", _release(request.param), {".": {"page": 2}}
    ) as base:
        yield base, request.param


@pytest.fixture
def wide_table(evidence_host):  # noqa: F811
    """A table with long lines, in a folder with a long name."""
    name = f"runs/{'77c3a87afdab41ce' * 4}/observations.csv"
    lines = "\n".join(",".join(f"column_{i:02d}" for i in range(40)) for _ in range(3))
    with _host_with_input(evidence_host, name, lines.encode(), None) as base:
        yield base


@pytest.mark.parametrize("width,height", [(1440, 850), (390, 640)])
def test_cited_pdf_page_opens_whole_with_its_number(
    cited_release, mounted_browser, width, height  # noqa: F811
):
    # Arrange
    base, scanned = cited_release
    context = mounted_browser.new_context(
        viewport={"width": width, "height": height},
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    try:
        page = context.new_page()
        page.goto(base + "?project=alice")
        overlay = page.locator('[data-overlay-id="value"]')
        overlay.wait_for()
        overlay.focus()
        overlay.press("Enter")
        detail = page.get_by_role("region", name="Claim detail")
        # Act
        detail.get_by_role("button", name="Input release.pdf").first.click()
        image = detail.locator(".lp-source-preview img")
        image.wait_for()
        image.scroll_into_view_if_needed()
        # Loaded, and laid out: the width is measured below.
        page.wait_for_function(
            "() => { const e = document.querySelector('.lp-source-preview img');"
            " return e.naturalWidth > 0 && e.getBoundingClientRect().width > 250; }"
        )
        observed = (
            detail.locator(".lp-source-page").inner_text(),
            detail.locator(".lp-source-page-note").count() == 1,
            image.get_attribute("alt"),
            image.evaluate(
                # Wide enough to read: the pane's full content width, no more.
                "e => Math.abs(e.getBoundingClientRect().width - "
                "e.parentElement.getBoundingClientRect().width) <= 1 && "
                "e.getBoundingClientRect().width > 250"
            ),
        )
        panel = detail.locator(".lp-source-preview")
        fitted = panel.evaluate("e => e.getBoundingClientRect().width")
        page.get_by_role("button", name="release.pdf, Page 2 / 2").click()
        enlarged = image.evaluate(
            "(e, fitted) => Math.round(e.getBoundingClientRect().width) === e.naturalWidth"
            # Only the page scrolls: the panel and its note keep their width.
            " && Math.abs(e.closest('.lp-source-preview').getBoundingClientRect().width"
            " - fitted) <= 1",
            fitted,
        )
        screenshots = os.environ.get("LP_SCREENSHOT_DIR")
        if screenshots:
            Path(screenshots).mkdir(parents=True, exist_ok=True)
            kind = "scanned" if scanned else "text"
            page.screenshot(path=str(Path(screenshots) / f"pdf-page-{kind}-{width}.png"))
    finally:
        context.close()
    # Assert
    assert (*observed, enlarged) == (
        "Page 2 / 2",
        scanned,
        "release.pdf, Page 2 / 2",
        True,
        True,
    )


@pytest.mark.parametrize("width,height", [(1440, 850), (390, 640)])
def test_a_wide_file_scrolls_in_its_own_box(wide_table, mounted_browser, width, height):  # noqa: F811
    # Arrange
    context = mounted_browser.new_context(
        viewport={"width": width, "height": height},
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    try:
        page = context.new_page()
        page.goto(wide_table + "?project=alice")
        overlay = page.locator('[data-overlay-id="value"]')
        overlay.wait_for()
        overlay.focus()
        overlay.press("Enter")
        detail = page.get_by_role("region", name="Claim detail")
        # Act
        detail.locator("button.lp-graph-node").filter(has_text="observations.csv").first.click()
        detail.locator(".lp-source-preview pre").wait_for()
        observed = detail.evaluate(
            "e => ({pane: e.scrollWidth - e.clientWidth,"
            " outside: [...e.querySelectorAll('.lp-claim-detail > *, .lp-source-preview > *')]"
            ".filter(x => x.getBoundingClientRect().right > e.getBoundingClientRect().right + 1).length,"
            " box: (p => p.scrollWidth > p.clientWidth)(e.querySelector('.lp-source-preview pre'))})"
        )
    finally:
        context.close()
    # Assert
    assert observed == {"pane": 0, "outside": 0, "box": True}
