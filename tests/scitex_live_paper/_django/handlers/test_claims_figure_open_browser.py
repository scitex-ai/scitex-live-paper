"""A figure claim opens its figure with provenance, in Chromium.

A real mounted Django server and the real reader over a scitex-writer
manuscript (the caption in ``contents/figures/caption_and_media``, the body
in ``contents/results.tex``), no mocks:

- selecting the figure claim shows the figure itself in the Selected claim
  pane (the figure port's fragment) with its source linked to the host's
  file page, and names the claim "Figure 1 — <caption title>", never the
  raw ``\\ref{...}`` it states;
- the HTML manuscript shows the figure (thumbnail, "Figure 1." and its
  caption) in a Figures section, ``Figure~\\ref{...}`` reads "Figure 1"
  linking to it, and the thumbnail opens the figure with its provenance.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from wsgiref.simple_server import make_server

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

DOC = "writer/01_manuscript/contents"
CAPTION = f"{DOC}/figures/caption_and_media/01_overview.tex"
SOURCE = "scripts/plot_overview.py"


def _prepare(host):
    root = host.roots["alice"]
    (root / CAPTION).parent.mkdir(parents=True)
    (root / DOC / "results.tex").write_text(
        "\\section{Results}\n"
        "Accuracy was \\vclaim{value} (Figure~\\ref{fig:01_overview}).\n"
    )
    (root / CAPTION).write_text(
        "%% The caption of the overview figure.\n"
        "\\caption{\\textbf{Overview of the classifiers.}\\\\\n"
        "\\textbf{A}, The test images.\n"
        "}\n"
        "\\label{fig:01_overview}\n"
    )
    (root / "figz").mkdir(exist_ok=True)
    (root / "figz" / "01_overview.svg").write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' width='80' height='40'>"
        "<rect width='80' height='40' fill='#2da44e'/></svg>"
    )
    (root / "scripts").mkdir(exist_ok=True)
    (root / SOURCE).write_text("print('plot')\n")
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"].append(
        {
            "claim_id": "overview",
            "claim_type": "figure",
            "claim_value": "\\ref{fig:01_overview}",
            "figure_id": "01_overview",
            "file_path": CAPTION,
            "line_number": 5,
            "source_file": SOURCE,
            "source_hash": "abc123",
            "status": "verified",
        }
    )
    registry.write_text(json.dumps(claims))
    report = host.reports["alice"]
    report["claims"][0]["location"] = {"file": f"{DOC}/results.tex", "line": 2}
    report["claims"].append(
        {
            "claim_id": "overview",
            "location": {"file": CAPTION, "line": 5},
            "state": "supported",
            "reason": "The figure matches its recorded run",
            "stated_text": "\\ref{fig:01_overview}",
            "source": {"file": SOURCE},
            "graph": {
                "nodes": [{"id": "c", "kind": "claim", "label": "overview"}],
                "edges": [],
            },
        }
    )
    host.navigation["alice"] = lambda path: {
        "file": "/alice/demo/blob/" + path.as_posix(),
        "folder": "/alice/demo/",
    }


def _shot(page, name):
    screenshots = os.environ.get("LP_SCREENSHOT_DIR")
    if screenshots:
        Path(screenshots).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(screenshots) / name), full_page=False)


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
    errors = []
    try:
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(
            f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice#claim-overview"
        )
        inspector = page.get_by_role("complementary", name="Claim evidence")
        pane = inspector.get_by_role("region", name="Claim detail")
        figure = pane.locator("figure.lp-claim-figure")
        figure.locator("img.lp-figure-image").wait_for()
        _shot(page, "figure-claim-pane.png")
        link = figure.locator(".lp-evidence-provenance a").first
        pane.locator(".lp-claim-more > summary").click()
        selected = {
            "title": pane.locator(".lp-claim-detail-value").inner_text(),
            "figure": figure.locator(".lp-claim-figure-name").inner_text(),
            "source": (link.inner_text(), link.get_attribute("href")),
            "stated": pane.locator(".lp-claim-values dd").first.inner_text(),
            "quote": pane.locator(".lp-claim-quote").inner_text(),
        }
        figure.locator(".lp-evidence-body").click()
        popup = page.locator(".lp-evidence-popup")
        popup.locator("img.lp-figure-image").wait_for()
        selected["popup"] = popup.locator(".lp-evidence-title").inner_text()
        popup.get_by_role("button", name="Close").click()

        inspector.get_by_role("tab", name="All claims", exact=False).click()
        row = inspector.locator(
            '.scitex-rich-pdf-feed .lp-claim[data-claim-id="overview"]'
        )
        listed = row.locator(".lp-claim-value").inner_text()

        tabs = page.get_by_role("tablist", name="Manuscript format")
        tabs.get_by_role("tab", name="HTML", exact=True).click()
        frame = page.frame_locator('iframe[title="Manuscript in HTML"]')
        frame.locator("html[data-lp-paper-ready]").wait_for(state="attached")
        section = frame.locator("section#lp-writer-figure-01_overview")
        thumbnail = section.locator('a.lp-tex-figure[data-figure-id="01_overview"]')
        thumbnail.scroll_into_view_if_needed()
        _shot(page, "figure-html-manuscript.png")
        reference = frame.locator("a.lp-tex-ref")
        html = {
            "heading": frame.locator(".lp-paper-figures-heading").inner_text(),
            "name": section.locator(".lp-figure-name").inner_text(),
            "thumbnail": thumbnail.is_visible(),
            "reference": (reference.inner_text(), reference.get_attribute("href")),
            "caption_has_latex": "\\caption" in section.locator("article").inner_text(),
        }
        thumbnail.click()
        popup.locator("img.lp-figure-image").wait_for()
        html["popup"] = popup.locator(".lp-evidence-title").inner_text()
        return selected, listed, html, errors
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def test_figure_claim_opens_its_figure_in_the_pane_list_and_html_manuscript(
    evidence_host, mounted_browser
):
    # Arrange
    _prepare(evidence_host)
    # Act
    observed = _observe(evidence_host, mounted_browser)
    # Assert
    assert observed == (
        {
            "title": "Figure 1 — Overview of the classifiers.",
            "figure": "Figure 1",
            "source": ("code: " + SOURCE, "/alice/demo/blob/" + SOURCE),
            "stated": "Figure 1",
            "quote": "Overview of the classifiers. A, The test images.",
            "popup": "figure:01_overview",
        },
        "Figure 1 — Overview of the classifiers.",
        {
            "heading": "Figures",
            "name": "Figure 1.",
            "thumbnail": True,
            "reference": ("1", "#lp-writer-figure-01_overview"),
            "caption_has_latex": False,
            "popup": "figure:01_overview",
        },
        [],
    )
