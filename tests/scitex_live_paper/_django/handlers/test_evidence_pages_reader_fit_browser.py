"""The reader stays readable inside a host page and on real claims (no mocks).

A real mounted Django server and the real reader: a host page that fixes a
dock over the bottom of the window does not cover the paper (the reader ends
above it and a whole page still fits); a claim registered with `[...]` tags
reads as its value and where it appears, with the tags gone from view; and a
graph of fifty inputs stays legible, scrolling inside its capped pane.
"""

from __future__ import annotations

import json

from .test_claims_evidence_panel_browser import _prepare
from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

DOCK = 60
LABEL = (
    "[paper_e1_e2_slices] [dev, clew 0.30.0, batch-2 A3 replay] E2-1 level-1 "
    "sufficiency: claims reproduced by re-running only the pruned graph / "
    "feasible claims: 51/51"
)
INPUTS = 50
BOX = (240.0, 30.0)


def _tall_graph(host):
    """Claim "value" registered with tags, resting on fifty inputs drawn one under another."""
    _prepare(host)
    root = host.roots["alice"]
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    for claim in claims["claims"]:
        if claim["claim_id"] == "value":
            # A scitex-writer claim: its label is "<context>: <display>".
            claim.update(
                claim_value="51/51",
                metadata={
                    "context": LABEL.rsplit(": ", 1)[0],
                    "value": {"display": "51/51"},
                },
            )
    registry.write_text(json.dumps(claims))
    nodes = [
        {"id": f"in{i}", "kind": "input", "label": f"data/run_{i:02d}.json"}
        for i in range(INPUTS)
    ]
    nodes.append({"id": "claim", "kind": "claim", "label": "value"})
    boxes, parts = {}, []
    for index, node in enumerate(nodes):
        x, y = 10.0, 10.0 + 40.0 * index
        boxes[node["id"]] = [x, y, *BOX]
        parts.append(
            f'<rect x="{x}" y="{y}" width="{BOX[0]}" height="{BOX[1]}" fill="#eef" stroke="#335"/>'
            f'<text x="{x + 6}" y="{y + 20}" font-size="12">{node["label"]}</text>'
        )
    width, height = 260.0, 20.0 + 40.0 * len(nodes)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}">' + "".join(parts) + "</svg>"
    )
    graph = host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"] = nodes
    graph["edges"] = [{"source": node["id"], "target": "claim"} for node in nodes[:-1]]
    graph["rendering"] = {
        "media_type": "image/svg+xml",
        "data": svg,
        "width": width,
        "height": height,
        "nodes": boxes,
        "engine": "reference 1.0",
    }
    return width


def test_a_host_dock_never_covers_the_paper(evidence_host, mounted_browser):
    # Arrange
    with _reader(mounted_browser, 1_440, 900) as page:
        page.wait_for_timeout(800)
        # Act: the host fixes a dock over the bottom of the window, after the reader.
        page.evaluate(
            """(height) => { const dock = document.createElement('div');
              Object.assign(dock.style, { position: 'fixed', left: 0, right: 0, bottom: 0,
                height: height + 'px', background: '#333', zIndex: 1000 });
              document.body.append(dock); dispatchEvent(new Event('resize')); }""",
            DOCK,
        )
        page.wait_for_timeout(1_200)
        _shot(page, "reader-host-dock-desktop")
        measured = page.evaluate(
            """() => { const s = document.querySelector('.lp-reader-document');
              const slot = document.querySelector('#live-paper-pdf > *');
              const pad = parseFloat(getComputedStyle(s).paddingBottom);
              return { root: document.querySelector('#live-paper-root').getBoundingClientRect().bottom,
                inner: s.getBoundingClientRect().bottom - pad,
                page: slot.getBoundingClientRect().bottom, window: innerHeight }; }"""
        )
        errors = page.lp_errors
    # Assert: the reader ends above the dock; the whole first page is in view.
    assert (
        measured["root"] <= measured["window"] - DOCK + 1,
        measured["page"] <= measured["inner"] + 1,
        errors,
    ) == (True, True, [])


def test_a_tagged_claim_reads_as_its_value_and_a_tall_graph_stays_legible(
    evidence_host, mounted_browser
):
    # Arrange
    natural = _tall_graph(evidence_host)
    with _reader(mounted_browser, 1_440, 900, "#claim-value") as page:
        pane = page.locator("#live-paper-claims .lp-claim-detail")
        # Act
        pane.locator(".lp-claim-dag img.lp-graph-image").wait_for()
        page.wait_for_function(
            "document.querySelector('.lp-claim-detail img.lp-graph-image').complete"
        )
        page.wait_for_timeout(500)
        _shot(page, "claim-title-tall-graph-desktop")
        title = pane.locator(".lp-claim-detail-value").inner_text()
        description = pane.locator(".lp-claim-detail-description").inner_text()
        full = pane.locator(".lp-claim-more").text_content()
        graph = pane.locator(".lp-claim-dag-svg").evaluate(
            """(view) => ({ height: view.getBoundingClientRect().height,
              scrolls: view.scrollHeight > view.clientHeight + 1,
              figure: view.querySelector('.lp-graph-figure').getBoundingClientRect().width })"""
        )
        errors = page.lp_errors
    # Assert: value first, no tags in view, the full text kept in Details; the
    # graph is capped in height, scrolls, and is shown at a legible size.
    assert (
        title.startswith("51/51 — "),
        description.startswith("E2-1 level-1 sufficiency"),
        "[" in title + description,
        LABEL in full,
        graph["height"] <= 0.42 * 900 + 1,
        graph["scrolls"],
        graph["figure"] >= 0.75 * natural - 1,
        errors,
    ) == (True, True, False, True, True, True, True, [])


def test_the_tagged_claim_on_a_phone(evidence_host, mounted_browser):
    # Arrange
    _tall_graph(evidence_host)
    with _reader(
        mounted_browser, 390, 844, "#claim-value", is_mobile=True, has_touch=True
    ) as page:
        pane = page.locator("#live-paper-claims .lp-claim-detail")
        # Act
        pane.locator(".lp-claim-detail-value").wait_for()
        page.wait_for_timeout(800)
        _shot(page, "claim-title-tall-graph-phone")
        title = pane.locator(".lp-claim-detail-value").inner_text()
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
        errors = page.lp_errors
    # Assert
    assert (title.startswith("51/51"), "[" in title, overflow, errors) == (
        True,
        False,
        False,
        [],
    )


def test_a_floating_dock_mounted_late_never_covers_the_paper(
    evidence_host, mounted_browser
):
    # Arrange
    with _reader(mounted_browser, 1_440, 900) as page:
        page.wait_for_timeout(800)
        # Act: as a hub does, a narrow dock floats 10 px above the bottom edge,
        # added to <body> after the reader (no resize event).
        page.evaluate(
            """() => { const dock = document.createElement('nav');
              Object.assign(dock.style, { position: 'fixed', bottom: '10px', left: '50%',
                width: '94px', marginLeft: '-47px', height: '120px', background: '#333',
                zIndex: 10050 });
              document.body.append(dock); }"""
        )
        page.wait_for_timeout(800)
        _shot(page, "reader-floating-dock-desktop")
        measured = page.evaluate(
            """() => ({ root: document.querySelector('#live-paper-root').getBoundingClientRect().bottom,
              dock: document.body.lastElementChild.getBoundingClientRect().top })"""
        )
        errors = page.lp_errors
    # Assert: the reader ends above the dock's top.
    assert (measured["root"] <= measured["dock"] + 1, errors) == (True, [])


def _wide_stacked_graph(host):
    """Claim "value" on a wide graph: a column of 24 inputs drawn left to right."""
    _prepare(host)
    columns = [[f"in{i}" for i in range(24)], ["run"], ["out"], ["claim"]]
    kinds = {"run": "process", "out": "output", "claim": "claim"}
    nodes, boxes, parts = [], {}, []
    box_w, box_h = 220.0, 36.0
    for column, ids in enumerate(columns):
        for row, node_id in enumerate(ids):
            label = "value" if node_id == "claim" else f"data/{node_id}.csv"
            nodes.append(
                {"id": node_id, "kind": kinds.get(node_id, "input"), "label": label}
            )
            x, y = 20.0 + column * 320.0, 20.0 + row * 48.0
            boxes[node_id] = [x, y, box_w, box_h]
            parts.append(
                f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" fill="#eef" stroke="#335"/>'
                f'<text x="{x + 8}" y="{y + 23}" font-size="12">{label}</text>'
            )
    width, height = 20.0 + 4 * 320.0, 40.0 + 24 * 48.0
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}">' + "".join(parts) + "</svg>"
    )
    graph = host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"] = nodes
    graph["edges"] = [{"source": f"in{i}", "target": "run"} for i in range(24)] + [
        {"source": "run", "target": "out"},
        {"source": "out", "target": "claim"},
    ]
    graph["rendering"] = {
        "media_type": "image/svg+xml",
        "data": svg,
        "width": width,
        "height": height,
        "nodes": boxes,
        "engine": "reference 1.0",
    }
    return box_h


def test_a_wide_graph_in_the_pane_keeps_10px_labels_and_opens_on_the_claim(
    evidence_host, mounted_browser
):
    # Arrange
    box_h = _wide_stacked_graph(evidence_host)
    with _reader(mounted_browser, 1_440, 900, "#claim-value") as page:
        pane = page.locator("#live-paper-claims .lp-claim-detail")
        # Act
        pane.locator(".lp-claim-dag img.lp-graph-image").wait_for()
        page.wait_for_function(
            "document.querySelector('.lp-claim-detail img.lp-graph-image').complete"
        )
        page.wait_for_timeout(600)
        _shot(page, "claim-wide-graph-desktop")
        measured = pane.locator(".lp-claim-dag-svg").evaluate(
            """(view) => { const node = view.querySelector('button.lp-graph-node[data-graph-focus]');
              const v = view.getBoundingClientRect(), n = node.getBoundingClientRect();
              return { box: n.height, scrolls: view.scrollWidth > view.clientWidth + 1,
                claimInView: n.left >= v.left - 1 && n.right <= v.right + 1
                  && n.top >= v.top - 1 && n.bottom <= v.bottom + 1 }; }"""
        )
        errors = page.lp_errors
    # Assert: labels (about a third of a box) are 10 px or more; the pane
    # scrolls; the claim is in view.
    assert (
        measured["box"] * 0.32 >= 9.9,
        measured["box"] <= box_h + 0.5,
        measured["scrolls"],
        measured["claimInView"],
        errors,
    ) == (True, True, True, True, [])
