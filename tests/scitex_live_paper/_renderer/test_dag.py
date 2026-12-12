"""A claim graph page shows the provider's drawing; live-paper draws nothing."""

from __future__ import annotations

import json
import re

from scitex_live_paper._renderer.dag import render_claim_graph

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40"><rect width="100" height="40"/></svg>'

ENTRY = {
    "claim_id": "auc",
    "state": "supported",
    "symbol": "✓",
    "label": "Supported by evidence",
    "reason": "ok",
    "location": {"file": "paper.tex", "line": 3},
    "source": {"file": "results.json", "locator": None},
    "failing_nodes": [],
    "details": [],
    "graph": {
        "nodes": [
            {"id": "f1", "kind": "output", "label": "results.json", "hash": "abc123"},
            {"id": "c", "kind": "claim", "label": "auc"},
        ],
        "edges": [{"source": "f1", "target": "c"}],
        "rendering": {
            "media_type": "image/svg+xml",
            "data": SVG,
            "width": 100,
            "height": 40,
            "nodes": {"f1": [0, 0, 40, 40], "c": [60, 0, 40, 40]},
            "engine": "test-engine 1",
        },
    },
}


def _drawing(page_html: str) -> dict:
    match = re.search(
        r'<script id="lp-graph-drawing" type="application/json">(.*?)</script>',
        page_html,
        re.DOTALL,
    )
    return json.loads(match.group(1))


def test_claim_page_embeds_the_providers_drawing(tmp_path):
    # Arrange
    out = tmp_path / "site"
    # Act
    page = render_claim_graph(ENTRY, out)
    drawing = _drawing(page.read_text())
    # Assert
    assert [n["id"] for n in drawing["nodes"]] == ["f1", "c"]


def test_claim_page_loads_no_mermaid(tmp_path):
    # Arrange
    out = tmp_path / "site"
    # Act
    html = render_claim_graph(ENTRY, out).read_text()
    # Assert
    assert "mermaid" not in html.lower()


def test_claim_page_names_the_engine_that_drew_it(tmp_path):
    # Arrange
    out = tmp_path / "site"
    # Act
    html = render_claim_graph(ENTRY, out).read_text()
    # Assert
    assert "drawn by test-engine 1" in html


def test_claim_page_ships_the_figure_script(tmp_path):
    # Arrange
    out = tmp_path / "site"
    # Act
    render_claim_graph(ENTRY, out)
    # Assert
    assert (out / "assets" / "graph-figure.js").is_file()


def test_undrawn_graph_ships_its_data_for_the_browser_to_draw(tmp_path):
    # Arrange: no rendering and a renderer that declines to draw.
    graph = {k: v for k, v in ENTRY["graph"].items() if k != "rendering"}
    entry = {**ENTRY, "graph": graph}

    class Declines:
        def render_graph(self, graph, options):
            return {"error": "no engine"}

    # Act
    out = tmp_path / "site"
    html = render_claim_graph(entry, out, renderer=Declines()).read_text()
    # Assert: a figure holder, the graph's data and the layout script.
    assert (
        'id="lp-dag-source"' in html,
        'id="lp-graph-data"' in html and "results.json" in html,
        (out / "assets" / "graph-layout.js").is_file(),
    ) == (True, True, True)
