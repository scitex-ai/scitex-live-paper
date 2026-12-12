"""Actual Django HTTP pages, authenticated assets and claim graphs in Chromium."""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
import shutil
import struct
import threading
import zipfile
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, make_server

import pytest
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import draw, evidence_host  # noqa: F401 - shared real host fixture

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright.sync_api import sync_playwright
else:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright


class QuietHandler(WSGIRequestHandler):
    def log_message(self, _format, *_args):
        pass


class Checks:
    """Expectations met along a long browser flow, asserted once at the end.

    Each test keeps ONE assertion (the observed outcome plus every unmet
    expectation), so a failing step is reported together with all the others
    instead of hiding them.
    """

    def __init__(self):
        self.failed = []

    def __call__(self, ok, what):
        if not ok:
            self.failed.append(what)


@pytest.fixture(scope="module")
def mounted_browser():
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Exception as error:
            if os.environ.get("LP_REQUIRE_BROWSER") == "1":
                raise
            pytest.skip(f"Chromium unavailable: {str(error).splitlines()[0]}")
        try:
            yield browser
        finally:
            browser.close()


def graph_nodes(host):
    return host.reports["alice"]["claims"][0]["graph"]["nodes"]


@pytest.mark.parametrize(
    "width,color", [(1440, "light"), (390, "light"), (390, "dark")]
)
def test_mounted_manuscript_graph_and_private_assets(
    evidence_host, mounted_browser, width, color
):
    # Arrange
    check = Checks()
    server = make_server("127.0.0.1", 0, WSGIHandler(), handler_class=QuietHandler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    base = f"http://127.0.0.1:{server.server_port}/mounted/paper/"
    try:
        context = mounted_browser.new_context(
            viewport={"width": width, "height": 850},
            color_scheme=color,
            extra_http_headers={"Authorization": "Bearer alice"},
        )
        page = context.new_page()
        errors, failures, violations = [], [], []
        observed = {}
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("requestfailed", lambda request: failures.append(request.url))
        page.add_init_script("""document.addEventListener('securitypolicyviolation',
            event => window.cspViolations = [...(window.cspViolations || []),
                event.violatedDirective + ': ' + event.blockedURI]);""")
        # Act
        response = page.goto(base + "paper.html?project=alice&working_dir=selected")
        observed["paper_status"] = response.status
        page.wait_for_selector("html[data-lp-paper-ready]", state="attached")
        observed["stated_value"] = (
            page.locator("mark#claim-value").inner_text().startswith("20")
        )
        observed["author_images"] = page.locator("img").count()
        page.click("mark#claim-value a")
        page.wait_for_selector("#lp-claim-panel [data-lp-rendered] img.lp-graph-image")
        panel = page.locator("#lp-claim-panel")
        observed["state"] = panel.get_attribute("data-support")
        observed["values_differ"] = (
            "20" in panel.inner_text() and "21" in panel.inner_text()
        )
        observed["panel_failures"] = page.locator(
            "#lp-claim-panel button.lp-graph-node[data-lp-failure]"
        ).count()
        page.keyboard.press("Escape")
        observed["closed"] = panel.is_hidden()
        observed["focus_restored"] = page.locator("mark#claim-value a").evaluate(
            "e => e === document.activeElement"
        )
        screenshots = os.environ.get("LP_SCREENSHOT_DIR")
        if screenshots:
            Path(screenshots).mkdir(parents=True, exist_ok=True)
            page.screenshot(
                path=str(Path(screenshots) / f"django-paper-{width}-{color}.png")
            )
        violations.extend(page.evaluate("window.cspViolations || []"))
        page.goto(base + "graph.html?project=alice&claim_id=value&working_dir=selected")
        page.wait_for_selector("button.lp-graph-node[data-lp-failure]")
        observed["graph_failures"] = page.locator(
            "button.lp-graph-node[data-lp-failure]"
        ).count()
        page.locator("button.lp-graph-node[data-lp-failure]").click()
        observed["node_details"] = page.locator("#lp-dag-overlay").is_visible()
        # No graph buttons: Ctrl + + zooms the graph under the pointer.
        graph_view = page.get_by_role("region", name="Evidence graph viewport")
        check(
            page.locator(".lp-graph-controls button").count() == 0,
            "no graph control buttons",
        )
        graph_view.hover()
        page.keyboard.press("Control+Equal")
        check(
            graph_view.get_attribute("data-zoom") == "125",
            "graph_view.get_attribute('data-zoom') == '125'",
        )
        violations.extend(page.evaluate("window.cspViolations || []"))
        refused = page.goto(base + "assets?project=bob&name=assets/paper.js")
        observed.update(
            refused_status=refused.status,
            errors=errors,
            failures=failures,
            violations=violations,
        )
        context.close()
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()
    # Assert
    assert (observed, check.failed) == (
        {
            "paper_status": 200,
            "stated_value": True,
            "author_images": 0,
            "state": "not_supported",
            "values_differ": True,
            "panel_failures": 1,
            "closed": True,
            "focus_restored": True,
            "graph_failures": 1,
            "node_details": True,
            "refused_status": 403,
            "errors": [],
            "failures": [],
            "violations": [],
        },
        [],
    )


# The phone viewport is short enough that the two-page fixture PDF overflows
# its pane (the wheel and page jumps have something to scroll), and tall
# enough that the open evidence drawer leaves the format tabs uncovered.
@pytest.mark.parametrize("width,height,embed", [(1440, 850, False), (390, 640, True)])
def test_reader_layout_keeps_pdf_and_claim_evidence_connected(
    evidence_host, mounted_browser, width, height, embed
):
    # Arrange
    check = Checks()
    fixture = Path(__file__).resolve().parents[2] / "fixtures" / "rich-provider.pdf"
    root = evidence_host.roots["alice"]
    shutil.copyfile(fixture, root / "manuscript.pdf")
    (root / "state.yaml").write_text("stage: draft\nversion: paper-v0.1\n")
    from scitex_live_paper.evidence.citations import (
        CITATION_REPORT,
        citation_verification,
    )

    citation = {
        "status": "verified",
        "claim_id": "value",
        "resolver_source": "fixture provider",
        "reason": "Fixture verification",
        "link": "https://example.org/article",
    }
    (root / CITATION_REPORT).write_text(
        json.dumps(citation_verification(fixture, {"fixture": citation}))
    )
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"] = [dict(claims["claims"][0], claim_id="value", claim_type="value")]
    claims["claims"].extend(
        [
            {
                "claim_id": "classifier-sentence",
                "claim_type": "text",
                "file_path": "manuscript.pdf",
                "claim_value": "The held-out classifier score improved.",
                "source_file": "results/summary.json",
            },
            {
                "claim_id": "test-statistic",
                "claim_type": "statistic",
                "file_path": "manuscript.pdf",
            },
            {
                "claim_id": "test-table",
                "claim_type": "table",
                "file_path": "manuscript.pdf",
            },
            {
                "claim_id": "test-figure",
                "claim_type": "figure",
                "file_path": "manuscript.pdf",
            },
        ]
    )
    registry.write_text(json.dumps(claims))
    claim_id = "value"
    (root / "pdf-anchors.json").write_text(
        json.dumps(
            {
                "pdf_sha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
                "anchors": {
                    claim_id: {"page": 1, "bbox": [50, 200, 100, 220]},
                    "classifier-sentence": {"page": 2, "bbox": [50, 160, 240, 176]},
                },
            }
        )
    )
    evidence_host.navigation["alice"] = lambda path: {
        "file": "/alice/demo/blob/" + path.as_posix(),
        "folder": "/alice/demo/",
    }
    script = b"print('computed value')\n"
    (root / "analysis.py").write_bytes(script)
    graph = evidence_host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"].append(
        {
            "id": "p1",
            "kind": "process",
            "label": "recorded-run",
            "script": {
                "file": "analysis.py",
                "hash": hashlib.sha256(script).hexdigest(),
            },
        }
    )
    grids = gzip.compress(struct.pack(">IIII", 2051, 10, 2, 2) + bytes(range(40)))
    (root / "samples.gz").write_bytes(grids)
    graph["nodes"].append(
        {
            "id": "data",
            "kind": "input",
            "label": "samples.gz",
            "hash": hashlib.sha256(grids).hexdigest(),
            "author_registered": True,
        }
    )
    archive_bytes = io.BytesIO()
    with zipfile.ZipFile(archive_bytes, "w") as archive:
        archive.writestr("notes.txt", "Archived source notes")
    stored_archive = archive_bytes.getvalue()
    (root / "sources.zip").write_bytes(stored_archive)
    graph["nodes"].append(
        {
            "id": "archive",
            "kind": "input",
            "label": "sources.zip",
            "hash": hashlib.sha256(stored_archive).hexdigest(),
        }
    )
    graph["edges"].append({"source": "archive", "target": "p1"})
    graph["edges"].append({"source": "data", "target": "p1"})
    graph["edges"].append({"source": "p1", "target": "output"})
    graph["rendering"] = draw(graph["nodes"])  # the provider redraws its graph
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    context = mounted_browser.new_context(
        viewport={"width": width, "height": height},
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    try:
        # Act
        page = context.new_page()
        graph_requests = []
        page.on(
            "request",
            lambda request: (
                graph_requests.append(request.url)
                if "/api/dag?" in request.url
                else None
            ),
        )
        base = f"http://127.0.0.1:{server.server_port}/mounted/paper/"
        response = page.goto(base + f"?project=alice&embed={int(embed)}")
        document = page.get_by_role("region", name="Manuscript", exact=True)
        document.locator("canvas").first.wait_for()
        page.get_by_role("link", name="Download PDF", exact=True).wait_for()
        toolbar = page.get_by_role("region", name="Manuscript information")
        stage_notice = toolbar.get_by_role("note")
        check(
            stage_notice.get_by_text("Not peer-reviewed", exact=False).is_visible(),
            "the stage notice is readable in the toolbar",
        )
        controls = toolbar.locator(".lp-reader-actions .stx-button:visible")
        theme_icon = toolbar.locator(".lp-pdf-theme-label")
        check(
            theme_icon.bounding_box()["width"] == theme_icon.bounding_box()["height"],
            "the theme selector is a square icon control",
        )
        check(
            toolbar.locator(".lp-claim-legend").count() == 0,
            "the claim key no longer occupies the reader toolbar",
        )
        bounds = controls.evaluate_all("""nodes => nodes.map(node => {
            const {top, height} = node.getBoundingClientRect();
            return {top, height};
        })""")
        check(
            len(bounds) >= 4 and len({control["height"] for control in bounds}) == 1,
            f"toolbar controls share one height: {bounds}",
        )
        if not embed:
            format_row = toolbar.get_by_role("tablist", name="Manuscript format")
            check(
                format_row.bounding_box()["y"] < bounds[0]["top"] + bounds[0]["height"],
                "the format tabs and PDF controls share the same toolbar row",
            )
            check(
                len({control["top"] for control in bounds}) == 1,
                f"desktop toolbar controls align in one row: {bounds}",
            )
            notice = stage_notice.bounding_box()
            check(
                bounds[0]["top"] <= notice["y"]
                and notice["y"] + notice["height"]
                <= bounds[0]["top"] + bounds[0]["height"],
                "desktop stage notice fits within the toolbar row",
            )
        navigation = page.get_by_role("navigation", name="PDF navigation")
        navigation_toggle = navigation.locator(".rpdf-nav-toggle")
        # The page rail starts open beside the paper, minimized on a phone.
        rail_open = "true" if width > 750 else "false"
        check(
            navigation_toggle.get_attribute("aria-expanded") == rail_open,
            "navigation_toggle.get_attribute('aria-expanded') == rail_open",
        )
        check(navigation.is_visible(), "navigation.is_visible()")
        check(
            navigation.bounding_box()["x"] < document.bounding_box()["x"],
            "navigation.bounding_box()['x'] < document.bounding_box()['x']",
        )
        check(
            not page.get_by_text("Bundle diagnostics", exact=True).count(),
            "not page.get_by_text('Bundle diagnostics', exact=True).count()",
        )
        check(
            not page.get_by_text("Archive event log", exact=True).count(),
            "not page.get_by_text('Archive event log', exact=True).count()",
        )
        check(
            page.get_by_role("combobox", name="PDF theme").is_visible(),
            "page.get_by_role('combobox', name='PDF theme').is_visible()",
        )
        root = page.locator("#live-paper-root")
        root.evaluate("node => node.dataset.paperStage = 'preprint'")
        check(
            document.locator(".stx-pdf-page").first.evaluate(
                "node => getComputedStyle(node, '::after').content"
            )
            == '"Preprint"',
            "document.locator('.stx-pdf-page').first.evaluate( 'node => getComputedStyle(node, '::after",
        )
        inspector = page.get_by_role("complementary", name="Claim evidence")
        row = inspector.locator(".scitex-rich-pdf-feed button").first
        pdf = document.bounding_box()
        if embed:
            arrangement_ok = not inspector.is_visible()
            toggle = page.get_by_role("button", name="Claim evidence", exact=True)
            toggle.click()
            row.wait_for()
            # The open sheet sits below the paper, never over it.
            navigation_ok = inspector.bounding_box()["y"] >= (
                document.bounding_box()["y"] + document.bounding_box()["height"] - 1
            )
            toggle.click()
        else:
            row.wait_for()
            evidence = inspector.bounding_box()
            arrangement_ok = (
                abs(
                    evidence["y"]
                    - page.locator(".lp-manuscript-pane").bounding_box()["y"]
                )
                < 2
                and evidence["x"] >= pdf["x"] + pdf["width"]
            )
            navigation_ok = pdf["width"] > 600
        pdf = document.bounding_box()
        scroller = document.evaluate("""node => ({
            document: node.scrollTop,
            host: window.scrollY,
            evidence: document.querySelector('#live-paper-claims').scrollTop,
        })""")
        page.mouse.move(pdf["x"] + pdf["width"] / 2, pdf["y"] + pdf["height"] / 2)
        page.mouse.wheel(0, 450)
        page.wait_for_function(
            "document.querySelector('.lp-reader-document').scrollTop > 0"
        )
        isolated_scroll = document.evaluate(
            """(node, before) =>
            window.scrollY === before.host &&
            document.querySelector('#live-paper-claims').scrollTop === before.evidence
        """,
            scroller,
        )
        overlay = document.locator('[data-overlay-id="value"]')
        overlay.wait_for()
        mark_status = overlay.get_attribute("data-status")
        status_color = page.wait_for_function("""() => {
            const element = document.querySelector('[data-overlay-id="value"]');
            if (!element) return false;
            const style = getComputedStyle(element);
            const verified = style.getPropertyValue("--lp-mark-verified").trim();
            return Boolean(verified) && style.getPropertyValue("--lp-rich-mark").trim() === verified;
        }""").json_value()
        overlay.scroll_into_view_if_needed()
        page.wait_for_timeout(190)
        snapped = overlay.evaluate("""button => {
            const rect = button.getBoundingClientRect();
            return document.elementFromPoint(rect.left - 3, rect.top + rect.height / 2) === button;
        }""")
        overlay.evaluate("""button => {
            document.dispatchEvent(new Event('scroll'));
            button.dispatchEvent(new PointerEvent('pointerenter', {pointerType: 'mouse'}));
        }""")
        page.wait_for_timeout(190)
        preview = inspector.get_by_role("region", name="Claim detail")
        hover_during_scroll = preview.count() > 0
        overlay.hover()
        preview.get_by_role("heading", name="Evidence graph", exact=True).wait_for()
        # The provider's drawing, shown as an image with one button per node.
        graph = preview.locator(".lp-claim-dag img.lp-graph-image")
        graph.wait_for()
        first_layout = graph.get_attribute("src")
        processor = preview.locator("button.lp-graph-node[data-node-id='p1']")
        check(
            processor.get_attribute("aria-label") == "Run analysis.py",
            "processor.get_attribute('aria-label') == 'Run analysis.py'",
        )
        check(
            hashlib.sha256(script).hexdigest()
            not in processor.get_attribute("aria-label"),
            "hashlib.sha256(script).hexdigest() not in processor.get_attribute('aria-label')",
        )
        marked_source = preview.locator("button.lp-graph-node[data-node-id='data']")
        check(
            marked_source.get_attribute("aria-label") == "Input samples.gz",
            "marked_source.get_attribute('aria-label') == 'Input samples.gz'",
        )
        check(
            preview.locator("button.lp-graph-node").count()
            == len(graph_nodes(evidence_host)),
            "preview.locator('button.lp-graph-node').count() == len(graph_nodes(evidence_host))",
        )
        viewport = preview.get_by_role("region", name="Evidence graph viewport")
        check(
            preview.locator(".lp-graph-controls button").count() == 0,
            "no graph control buttons",
        )
        before_zoom = graph.bounding_box()["width"]
        node_box = preview.locator("button.lp-graph-node").first.bounding_box()
        check(node_box["height"] * 0.32 >= 9.9, "graph labels are 10 px or more")
        pdf_before_zoom = document.evaluate(
            "pane => [pane.scrollTop, pane.querySelector('canvas').getBoundingClientRect().width]"
        )
        viewport.hover()
        for _ in range(3):
            page.keyboard.press("Control+Equal")
        check(
            viewport.get_attribute("data-zoom") == "195",
            "viewport.get_attribute('data-zoom') == '195'",
        )
        check(
            graph.bounding_box()["width"] > before_zoom,
            "graph.bounding_box()['width'] > before_zoom",
        )
        check(
            viewport.get_attribute("data-can-pan") is not None,
            "viewport.get_attribute('data-can-pan') is not None",
        )
        viewport.scroll_into_view_if_needed()
        viewport.evaluate("node => node.scrollLeft = 0")
        box = viewport.bounding_box()
        x, y = box["x"] + box["width"] * 0.8, box["y"] + 3
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x - 40, y, steps=4)
        page.mouse.up()
        check(
            viewport.evaluate("node => node.scrollLeft") > 0,
            "viewport.evaluate('node => node.scrollLeft') > 0",
        )
        check(
            document.evaluate(
                "pane => [pane.scrollTop, pane.querySelector('canvas').getBoundingClientRect().width]"
            )
            == pdf_before_zoom,
            "document.evaluate( 'pane => [pane.scrollTop, pane.querySelector('canvas').getBoundingClien",
        )
        viewport.hover()
        page.keyboard.press("Control+-")
        check(
            viewport.get_attribute("data-zoom") == "156",
            "viewport.get_attribute('data-zoom') == '156'",
        )
        page.keyboard.press("Control+0")
        check(
            viewport.get_attribute("data-zoom") == "100",
            "viewport.get_attribute('data-zoom') == '100'",
        )
        check(
            document.evaluate(
                "pane => [pane.scrollTop, pane.querySelector('canvas').getBoundingClientRect().width]"
            )
            == pdf_before_zoom,
            "document.evaluate( 'pane => [pane.scrollTop, pane.querySelector('canvas').getBoundingClien",
        )
        # Downloads are in the graph's right-click menu.
        for format, signature in (
            ("SVG", b"<svg"),
            ("PNG", bytes.fromhex("89504e470d0a1a0a")),
        ):
            viewport.click(button="right")
            with page.expect_download() as pending_graph:
                page.get_by_role("menuitem", name="Download " + format).click()
            image = pending_graph.value
            check(
                image.suggested_filename == "evidence-graph." + format.lower(),
                "image.suggested_filename == 'evidence-graph.' + format.lower()",
            )
            check(
                image.path().read_bytes().startswith(signature),
                "image.path().read_bytes().startswith(signature)",
            )

        reference = preview.get_by_role("button", name="Run analysis.py", exact=True)
        reference.hover()
        preview.get_by_text("print('computed value')", exact=True).wait_for()
        preview.locator("button.lp-graph-node.lp-source-highlight").wait_for()
        language = preview.locator("pre code").get_attribute("class")
        file_action = preview.get_by_role("link", name="Open file", exact=True)
        folder_action = preview.get_by_role(
            "link", name="Open containing folder", exact=True
        )
        source_action_urls = (
            file_action.get_attribute("href"),
            folder_action.get_attribute("href"),
            file_action.get_attribute("target"),
        )
        code = preview.locator(".lp-source-preview pre")
        pdf_theme = page.get_by_role("combobox", name="PDF theme")
        check(pdf_theme.input_value() == "auto", "pdf_theme.input_value() == 'auto'")
        raster = document.locator(".stx-pdf-page > canvas:first-child").first
        graph_card = preview.locator(".lp-claim-dag")
        graph_themes = []
        code_colors = []
        for theme in ("light", "dark"):
            page.evaluate(
                """theme => {
              document.documentElement.dataset.theme = theme;
              document.querySelectorAll("[data-theme]").forEach(node => node.dataset.theme = theme);
            }""",
                theme,
            )
            code_colors.append(code.evaluate("node => getComputedStyle(node).color"))
            graph_themes.append(
                (
                    graph_card.evaluate(
                        "node => getComputedStyle(node).backgroundColor"
                    ),
                    graph.get_attribute("src"),
                )
            )
            pdf_filter = raster.evaluate("node => getComputedStyle(node).filter")
            check(
                (pdf_filter != "none") == (theme == "dark"),
                "(pdf_filter != 'none') == (theme == 'dark')",
            )
        check(
            graph.get_attribute("src") == first_layout,
            "graph.get_attribute('src') == first_layout",
        )
        # The card follows the theme; the provider's drawing is shown unchanged.
        check(
            graph_themes[0][0] != graph_themes[1][0],
            "graph_themes[0][0] != graph_themes[1][0]",
        )
        check(
            graph_themes[0][1] == graph_themes[1][1] == first_layout,
            "graph_themes[0][1] == graph_themes[1][1] == first_layout",
        )
        check(
            overlay.evaluate("node => getComputedStyle(node).filter") == "none",
            "overlay.evaluate('node => getComputedStyle(node).filter') == 'none'",
        )
        pdf_theme.select_option("light")
        check(
            raster.evaluate("node => getComputedStyle(node).filter") == "none",
            "raster.evaluate('node => getComputedStyle(node).filter') == 'none'",
        )
        pdf_theme.select_option("dark")
        check(
            "invert" in raster.evaluate("node => getComputedStyle(node).filter"),
            "'invert' in raster.evaluate('node => getComputedStyle(node).filter')",
        )
        check(
            page.evaluate("localStorage.getItem('live-paper.pdf-theme')") == "dark",
            "page.evaluate('localStorage.getItem('live-paper.pdf-theme')') == 'dark'",
        )
        pdf_theme.select_option("auto")
        source_lists = preview.get_by_text("Browse sources", exact=True).count()
        source_link_is_claim_bound = "claim_id=value" in preview.get_by_role(
            "link", name="Open full evidence graph"
        ).get_attribute("href")
        marked = overlay.get_attribute("data-appearance") == "highlight"
        source_selected = reference.get_attribute("aria-pressed")
        reference.click()
        gzip_node = preview.get_by_role("button", name="Input samples.gz", exact=True)
        gzip_node.hover()
        page.wait_for_timeout(110)
        pinned_source = preview.get_by_text(
            "print('computed value')", exact=True
        ).is_visible()
        gzip_node.click()
        preview.get_by_text("Gzip-compressed file.", exact=False).wait_for()
        guessed_images = preview.locator(
            ".lp-source-preview canvas, .lp-source-preview img"
        ).count()
        preview.get_by_role("button", name="Input sources.zip", exact=True).click()
        archive_member = preview.get_by_role("button", name="notes.txt", exact=True)
        archive_member.click()
        preview.get_by_text("Archived source notes", exact=True).wait_for()
        preview.get_by_role("button", name="Archive contents", exact=True).click()
        archive_member.wait_for()
        archive_round_trip = archive_member.is_visible()
        page.keyboard.press("Escape")
        preview.wait_for(state="hidden")
        overlay.focus()
        before_reopen = len(graph_requests)
        overlay.press("Enter")
        preview.wait_for()
        graph.wait_for()
        fresh_graph = (
            len(graph_requests) > before_reopen
            and graph.get_attribute("src") == first_layout
        )
        page.keyboard.press("Escape")
        preview.wait_for(state="hidden")
        focus_restored = overlay.evaluate("button => button === document.activeElement")
        if embed:
            toggle.click()
        row.click()
        overlay_selected = overlay.get_attribute("aria-current") == "true"
        all_claims_tab = inspector.get_by_role("tab", name="All claims", exact=False)
        all_claims_tab.click()
        preview.wait_for(state="hidden")
        inspector.get_by_role("link", name="Calculation traces", exact=False).wait_for()
        type_tabs = inspector.get_by_role("tablist", name="Claim type")
        feed = inspector.locator(".scitex-rich-pdf-feed")
        search = inspector.get_by_role("searchbox", name="Search claims")
        check(
            feed.get_by_role("button").count() == 5,
            "feed.get_by_role('button').count() == 5",
        )
        type_tabs.get_by_role("tab", name="All", exact=True).press("ArrowRight")
        sentences = type_tabs.get_by_role("tab", name="Sentences", exact=True)
        check(
            sentences.get_attribute("aria-selected") == "true",
            "sentences.get_attribute('aria-selected') == 'true'",
        )
        check(
            all_claims_tab.get_attribute("aria-selected") == "true",
            "all_claims_tab.get_attribute('aria-selected') == 'true'",
        )
        check(
            feed.get_by_role("button").all_text_contents() == ["classifier-sentence"],
            "feed.get_by_role('button').all_text_contents() == ['classifier-sentence']",
        )
        search.fill("SCORE summary.json")
        check(
            feed.get_by_role("button").all_text_contents() == ["classifier-sentence"],
            "feed.get_by_role('button').all_text_contents() == ['classifier-sentence']",
        )
        type_tabs.get_by_role("tab", name="Values", exact=True).click()
        inspector.get_by_text("No claims match these filters.", exact=True).wait_for()
        search.fill("")
        check(
            feed.get_by_role("button").all_text_contents() == ["value"],
            "feed.get_by_role('button').all_text_contents() == ['value']",
        )
        for label, claim in (
            ("Statistics", "test-statistic"),
            ("Tables", "test-table"),
            ("Figures", "test-figure"),
        ):
            type_tabs.get_by_role("tab", name=label, exact=True).click()
            check(
                feed.get_by_role("button").all_text_contents() == [claim],
                "feed.get_by_role('button').all_text_contents() == [claim]",
            )
        type_tabs.get_by_role("tab", name="All", exact=True).click()
        check(
            row.get_attribute("aria-current") == "true",
            "row.get_attribute('aria-current') == 'true'",
        )
        all_claims_tab.press("ArrowLeft")
        preview.wait_for()
        with page.expect_download() as pending:
            page.get_by_role("link", name="Download PDF", exact=True).click()
        download = pending.value
        exports = []
        # Every page has a slot from the start; only pages near the viewport are
        # rendered (js/pdf-pages.js), so counting rendered pages is timing-dependent.
        page_count = document.locator(".lp-pdf-page-slot").count()
        for title in ("With highlights", "With highlights and selected graph"):
            page.locator("[aria-label='PDF download options']").click()
            with page.expect_download() as generated:
                page.get_by_role("button", name=title, exact=True).click()
            file = generated.value.path().read_bytes()
            count = page.evaluate(
                """async encoded => {
                const pdfjs = await import('/static/live_paper/pdfjs/pdf.min.mjs');
                pdfjs.GlobalWorkerOptions.workerSrc = '/static/live_paper/pdfjs/pdf.worker.min.mjs';
                const data = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
                const pdf = await pdfjs.getDocument({data}).promise;
                const count = pdf.numPages;
                await pdf.destroy();
                return count;
            }""",
                base64.b64encode(file).decode(),
            )
            exports.append(
                (
                    generated.value.suggested_filename,
                    count,
                    file != fixture.read_bytes(),
                )
            )
        check(
            inspector.get_by_role("tab", name="Selected claim").is_visible(),
            "inspector.get_by_role('tab', name='Selected claim').is_visible()",
        )
        sentence_overlay = document.locator('[data-overlay-id="classifier-sentence"]')

        def expect_pdf_jump():
            page.wait_for_function("""() => {
              const pane = document.querySelector('.lp-reader-document');
              const anchor = pane.querySelector('[data-overlay-id="classifier-sentence"]');
              if (!anchor) return false;
              const rect = anchor.getBoundingClientRect();
              const view = pane.getBoundingClientRect();
              return rect.top >= view.top && rect.bottom <= view.bottom;
            }""")
            check(
                page.evaluate("window.scrollY") == scroller["host"],
                "page.evaluate('window.scrollY') == scroller['host']",
            )
            check(
                sentence_overlay.get_attribute("aria-current") == "true",
                "sentence_overlay.get_attribute('aria-current') == 'true'",
            )

        all_claims_tab.click()
        feed.get_by_role("button", name="test-statistic", exact=True).click()
        check(
            preview.get_by_role("button", name="Show in PDF").count() == 0,
            "preview.get_by_role('button', name='Show in PDF').count() == 0",
        )
        all_claims_tab.click()
        document.evaluate("node => node.scrollTop = 0")
        feed.get_by_role("button", name="classifier-sentence", exact=True).press(
            "Enter"
        )
        expect_pdf_jump()
        document.evaluate("node => node.scrollTop = 0")
        check(
            preview.get_by_role("button", name="Show in PDF", exact=True).count() == 0,
            "the Selected claim pane has no duplicate Show in PDF control",
        )
        all_claims_tab.click()
        feed.get_by_role("button", name="classifier-sentence", exact=True).press(
            "Enter"
        )
        expect_pdf_jump()

        if navigation_toggle.get_attribute("aria-expanded") == "false":
            navigation_toggle.click()
        navigation.get_by_role("button", name="Page 1", exact=True).wait_for()
        thumbnail = navigation.locator("canvas").first
        thumbnail.wait_for()
        if not embed:
            # Page 1's slot: it exists whether or not page 1 is rendered (pages
            # far from the viewport are released, see js/pdf-pages.js).
            pdf_page = document.locator(".lp-pdf-page-slot").first
            thumbnail_width = thumbnail.bounding_box()["width"]
            pdf_width = pdf_page.bounding_box()["width"]

            thumbnail.hover()
            page.keyboard.press("Control+=")
            check(
                thumbnail.bounding_box()["width"] > thumbnail_width,
                "thumbnail.bounding_box()['width'] > thumbnail_width",
            )
            check(
                pdf_page.bounding_box()["width"] == pdf_width,
                "pdf_page.bounding_box()['width'] == pdf_width",
            )
            page.keyboard.press("Control+0")
            check(
                thumbnail.bounding_box()["width"] == thumbnail_width,
                "thumbnail.bounding_box()['width'] == thumbnail_width",
            )

            document.hover()
            page.keyboard.press("Control+=")
            page.wait_for_function(
                "width => parseFloat(document.querySelector('.lp-pdf-page-slot')?.style.width) > width",
                arg=pdf_width,
            )
            check(
                thumbnail.bounding_box()["width"] == thumbnail_width,
                "thumbnail.bounding_box()['width'] == thumbnail_width",
            )
            page.keyboard.press("Control+0")
            page.wait_for_function(
                """width => {
                    const page = document.querySelector('.lp-pdf-page-slot');
                    return page && Math.abs(page.getBoundingClientRect().width - width) < 1;
                }""",
                arg=pdf_width,
            )

        navigation.get_by_role("button", name="Page 2", exact=True).click()
        page.wait_for_function(
            "document.querySelector('.lp-reader-document').scrollTop > 0"
        )
        navigation.get_by_role("button", name="Bookmarks", exact=True).click()
        navigation.get_by_role("button", name="References", exact=True).click()
        reference = document.locator(
            ".lp-bibliography-highlight", has_text="Second page destination"
        )
        reference.wait_for(state="visible")
        check(
            reference.get_attribute("data-status") == "verified",
            "reference.get_attribute('data-status') == 'verified'",
        )
        # Marked in the legend's verified green (claim-marks.css; lighter on a dark page).
        check(
            reference.evaluate(
                "node => { const probe = document.createElement('i'); probe.style.color = 'var(--lp-mark-verified)'; node.append(probe); const green = getComputedStyle(probe).color; probe.remove(); return getComputedStyle(node).boxShadow.includes(green); }"
            ),
            "reference box-shadow uses --lp-mark-verified",
        )
        navigation_toggle.click()
        reference.evaluate("node => node.click()")
        citation_pane = inspector.get_by_role("region", name="Citation evidence")
        citation_pane.get_by_text("Scholar provider · fixture provider").wait_for()
        citation_pane.locator(".lp-claim-dag-svg").wait_for()
        citation_pane.get_by_role("button", name="Close", exact=True).click()
        if embed:
            page.get_by_role("button", name="Claim evidence", exact=True).click()
        navigation_toggle.click()
        docked_width = document.bounding_box()["width"]
        navigation_toggle.click()
        bookmarks_work = (
            navigation.is_visible()
            and navigation_toggle.get_attribute("aria-expanded") == "false"
        )
        if not embed:
            check(
                document.bounding_box()["width"] > docked_width,
                "document.bounding_box()['width'] > docked_width",
            )
        navigation_toggle.click()
        check(
            navigation.get_by_role(
                "button", name="References", exact=True
            ).is_visible(),
            "navigation.get_by_role('button', name='References', exact=True).is_visible()",
        )
        navigation.get_by_role("button", name="References", exact=True).press("Escape")
        check(
            navigation.is_visible()
            and navigation_toggle.get_attribute("aria-expanded") == "false",
            "navigation.is_visible() and navigation_toggle.get_attribute('aria-expanded') == 'false'",
        )
        check(
            navigation_toggle.evaluate("node => node === document.activeElement"),
            "navigation_toggle.evaluate('node => node === document.activeElement')",
        )
        share = page.get_by_role("button", name="Share", exact=True)
        page.evaluate(
            "Object.defineProperty(navigator, 'clipboard', {value: undefined})"
        )
        if embed:
            page.get_by_role("button", name="Claim evidence", exact=True).click()
        inspector.get_by_role("tab", name="All claims", exact=False).click()
        share.click()
        paper_link = page.get_by_role("textbox", name="Share link").input_value()
        check(
            paper_link == base + "?project=alice&shared=1",
            "paper_link == base + '?project=alice&shared=1'",
        )
        row.click()
        share.click()
        claim_link = page.get_by_role("textbox", name="Share link").input_value()
        check(
            claim_link == paper_link + "&claim=value",
            "claim_link == paper_link + '&claim=value'",
        )
        linked = context.new_page()
        linked.goto(claim_link + f"&embed={int(embed)}")
        linked.get_by_role("region", name="Claim detail").wait_for()
        check(
            linked.locator(".lp-claim-detail").get_attribute("data-claim-id")
            == claim_id,
            "linked.locator('.lp-claim-detail').get_attribute('data-claim-id') == claim_id",
        )
        check(
            linked.locator('[data-overlay-id="value"]').get_attribute("aria-current")
            == "true",
            "linked.locator('[data-overlay-id='value']').get_attribute('aria-current') == 'true'",
        )
        linked.close()
        format_tabs = page.get_by_role("tablist", name="Manuscript format")
        pdf_tab = format_tabs.get_by_role("tab", name="PDF", exact=True)
        html_tab = format_tabs.get_by_role("tab", name="HTML", exact=True)
        check(
            pdf_tab.get_attribute("aria-selected") == "true",
            "pdf_tab.get_attribute('aria-selected') == 'true'",
        )
        original_url = page.url
        original_scroll = document.evaluate("node => node.scrollTop")
        html_tab.click()
        frame = page.frame_locator('iframe[title="Manuscript in HTML"]')
        frame.locator("html[data-lp-paper-ready]").wait_for(state="attached")
        frame.locator("mark#claim-value a").click()
        check(
            page.url == original_url and document.is_hidden(),
            "page.url == original_url and document.is_hidden()",
        )
        check(
            frame.locator("[data-stx-app-header]").count() == 0,
            "frame.locator('[data-stx-app-header]').count() == 0",
        )
        check(
            preview.get_by_role("button", name="Show in PDF", exact=True).count() == 0,
            "HTML manuscript evidence has no duplicate Show in PDF control",
        )
        pdf_tab.click()
        check(
            page.url == original_url and document.is_visible(),
            "page.url == original_url and document.is_visible()",
        )
        check(
            document.evaluate("node => node.scrollTop") == original_scroll,
            "document.evaluate('node => node.scrollTop') == original_scroll",
        )
        observed = (
            response.status,
            arrangement_ok,
            navigation_ok,
            isolated_scroll,
            row.get_attribute("aria-current"),
            preview.is_visible(),
            page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
            overlay_selected,
            download.suggested_filename,
            download.path().read_bytes() == fixture.read_bytes(),
            source_selected,
            source_link_is_claim_bound,
            marked,
            focus_restored,
            guessed_images,
            mark_status,
            status_color,
            language,
            source_lists,
            snapped,
            hover_during_scroll,
            pinned_source,
            archive_round_trip,
            page.locator(".lp-rich-preview").count(),
            source_action_urls,
            code_colors,
            bookmarks_work,
            fresh_graph,
            exports,
        )
        if not embed:
            pdf_actions = page.get_by_role("menu", name="PDF page actions")
            overlay.click(button="right")
            check(
                pdf_actions.get_by_role(
                    "menuitem", name="View claim evidence"
                ).is_visible(),
                "pdf_actions.get_by_role('menuitem', name='View claim evidence').is_visible()",
            )
            page.keyboard.press("Escape")
            check(pdf_actions.is_hidden(), "pdf_actions.is_hidden()")
            check(
                overlay.evaluate("node => node === globalThis.document.activeElement"),
                "overlay.evaluate('node => node === globalThis.document.activeElement')",
            )
            document.focus()
            page.keyboard.press("Shift+F10")
            check(
                pdf_actions.get_by_role(
                    "menuitem", name="Fit width", exact=False
                ).is_visible(),
                "pdf_actions.get_by_role('menuitem', name='Fit width', exact=False).is_visible()",
            )
            page.keyboard.press("Escape")
            check(pdf_actions.is_hidden(), "pdf_actions.is_hidden()")
            page.emulate_media(reduced_motion="reduce")
            page_two = document.locator(".stx-pdf-page").nth(1)
            page_two.evaluate(
                "node => node.scrollIntoView({block: 'start', behavior: 'instant'})"
            )
            page.wait_for_timeout(240)
            page_two.click(button="right", position={"x": 12, "y": 25})
            check(
                pdf_actions.get_by_role("menuitem", name="View claim evidence").count()
                == 0,
                "pdf_actions.get_by_role('menuitem', name='View claim evidence').count() == 0",
            )
            pdf_actions.get_by_role("menuitem", name="Hand tool", exact=True).click()
            check(
                document.get_attribute("data-pdf-pan") == "",
                "document.get_attribute('data-pdf-pan') == ''",
            )
            page_two.click(button="right", position={"x": 12, "y": 25})
            pdf_actions.get_by_role("menuitem", name="Select text", exact=True).click()
            check(
                document.get_attribute("data-pdf-pan") is None,
                "document.get_attribute('data-pdf-pan') is None",
            )
            page_two.click(button="right", position={"x": 12, "y": 25})
            pdf_actions.get_by_role(
                "menuitem", name="Add note here", exact=True
            ).click()
            target = inspector.get_by_role("combobox", name="Attach to")
            target.wait_for()
            check(
                target.locator("option:checked").inner_text()
                == "PDF page 2 · note location",
                "target.locator('option:checked').inner_text() == 'PDF page 2 · note location'",
            )
            editor = inspector.get_by_role("textbox", name="Comment", exact=True)
            editor.fill("A note at this PDF location.")
            with page.expect_response(
                lambda r: "/api/comments" in r.url and r.request.method == "POST"
            ) as note:
                inspector.get_by_role("button", name="Post comment", exact=True).click()
            check(
                note.value.json()["comment"]["target"]["page"] == 2,
                "note.value.json()['comment']['target']['page'] == 2",
            )
            check(
                len(note.value.json()["comment"]["target"]["bbox"]) == 4,
                "len(note.value.json()['comment']['target']['bbox']) == 4",
            )
            page_two.get_by_role(
                "button", name="Comment: A note at this PDF location."
            ).wait_for()
            inspector.get_by_role("tab", name="Selected claim", exact=True).click()
        comments_tab = inspector.get_by_role("tab", name="Comments", exact=True)
        check(
            preview.get_by_role("textbox", name="Comment", exact=True).count() == 0,
            "preview.get_by_role('textbox', name='Comment', exact=True).count() == 0",
        )
        comments_tab.click()
        discussion = inspector.get_by_role("region", name="Comments", exact=True)
        attach_to = discussion.get_by_role("combobox", name="Attach to")
        check(attach_to.input_value() == "page", "attach_to.input_value() == 'page'")
        post = discussion.get_by_role("button", name="Post comment", exact=True)
        check(
            post.evaluate("node => node.getBoundingClientRect().height") >= 30,
            "post.evaluate('node => node.getBoundingClientRect().height') >= 30",
        )
        box = discussion.get_by_role("textbox", name="Comment", exact=True)
        box.fill("Check the units on this page.")
        with page.expect_response(
            lambda r: "/api/comments" in r.url and r.request.method == "POST"
        ) as posted:
            post.click()
        check(posted.value.ok, "posted.value.ok")
        discussion.get_by_text("Check the units on this page.", exact=True).wait_for()
        attach_to.select_option("claim")
        box.fill("Where did this value come from?")
        post.click()
        discussion.get_by_text("Where did this value come from?", exact=True).wait_for()
        inspector.get_by_role("tab", name="Selected claim", exact=True).click()
        comments_tab.click()
        discussion.get_by_text("Check the units on this page.", exact=True).wait_for()
        check(
            discussion.get_by_role("listitem")
            .get_by_text("Claim · value", exact=False)
            .count()
            == 1,
            "discussion.get_by_role('listitem').get_by_text('Claim · value', exact=False).count() == 1",
        )
        screenshots = os.environ.get("LP_SCREENSHOT_DIR")
        if screenshots:
            Path(screenshots).mkdir(parents=True, exist_ok=True)
            page.screenshot(
                path=str(Path(screenshots) / f"reader-workspace-{width}.png")
            )
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()

    # Assert
    assert (check.failed, observed) == (
        [],
        (
            200,
            True,
            True,
            True,
            "true",
            True,
            True,
            True,
            "manuscript.pdf",
            True,
            "true",
            True,
            True,
            True,
            0,
            "verified",
            True,
            "language-python",
            0,
            True,
            False,
            True,
            True,
            0,
            ("/alice/demo/blob/analysis.py", "/alice/demo/", "_blank"),
            ["rgb(36, 41, 47)", "rgb(230, 237, 243)"],
            True,
            True,
            [
                ("manuscript-highlighted.pdf", page_count, True),
                ("manuscript-with-evidence-graph.pdf", page_count + 1, True),
            ],
        ),
    )
