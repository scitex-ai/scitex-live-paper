"""A figure in the HTML manuscript opens with its provenance, in Chromium.

A real mounted Django server and the real reader: the thumbnail of a shipped
figure (``figz/<id>.svg``) asks the reader for the figure port, whose popup
shows the figure and links its source script to the host's file page.
"""

from __future__ import annotations

import json
import threading
from wsgiref.simple_server import make_server

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

SOURCE = "scripts/plot_accuracy.py"


def _prepare(host):
    root = host.roots["alice"]
    (root / "paper.tex").write_text(
        "\\vclaim{value} is plotted below.\n\\includegraphics{figures/fig-t1.pdf}\n"
    )
    (root / "figz").mkdir(exist_ok=True)
    (root / "figz" / "fig-t1.svg").write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='20'/>"
    )
    (root / "scripts").mkdir(exist_ok=True)
    (root / SOURCE).write_text("print('plot')\n")
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"].append(
        {
            "claim_id": "fig-claim",
            "claim_type": "figure",
            "figure_id": "fig-t1",
            "file_path": "paper.tex",
            "source_file": SOURCE,
            "source_hash": "abc123",
        }
    )
    registry.write_text(json.dumps(claims))
    host.navigation["alice"] = lambda path: {
        "file": "/alice/demo/blob/" + path.as_posix(),
        "folder": "/alice/demo/",
    }


def _open_figure_from_html(host, browser):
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
        tabs = page.get_by_role("tablist", name="Manuscript format")
        tabs.get_by_role("tab", name="HTML", exact=True).click()
        frame = page.frame_locator('iframe[title="Manuscript in HTML"]')
        frame.locator("html[data-lp-paper-ready]").wait_for(state="attached")
        frame.locator('a.lp-tex-figure[data-figure-id="fig-t1"]').click()
        popup = page.locator(".lp-evidence-popup")
        popup.locator("img.lp-figure-image").wait_for()
        link = popup.locator(".lp-evidence-provenance a").first
        return (
            popup.locator(".lp-evidence-title").inner_text(),
            link.get_attribute("href"),
            link.get_attribute("target"),
            popup.locator(".lp-evidence-provenance span").all_inner_texts(),
        )
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def test_html_figure_thumbnail_opens_the_figure_with_linked_provenance(
    evidence_host, mounted_browser
):
    # Arrange
    _prepare(evidence_host)
    # Act
    observed = _open_figure_from_html(evidence_host, mounted_browser)
    # Assert
    assert observed == (
        "figure:fig-t1",
        "/alice/demo/blob/" + SOURCE,
        "_blank",
        ["hash: abc123", "figure file: figz/fig-t1.svg"],
    )
