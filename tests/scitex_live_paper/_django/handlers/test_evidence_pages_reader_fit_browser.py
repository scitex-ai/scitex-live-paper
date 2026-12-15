"""The reader stays readable inside a host page and on real claims (no mocks).

A real mounted Django server and the real reader: a host page that fixes a
dock over the bottom of the window does not cover the paper (the reader ends
above it and a whole page still fits); a claim registered with `[...]` tags
reads as its value and where it appears, with the tags gone from view; and the
claim's evidence reads as a chain of text rows (claim, output, run, inputs),
sibling inputs as one row that opens on a tap, on a desktop and an iPhone.
"""

from __future__ import annotations

import json

import pytest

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
              const pad = parseFloat(getComputedStyle(s).paddingBottom);
              s.scrollTop = s.scrollHeight;
              const slots = document.querySelectorAll('#live-paper-pdf > *');
              return { root: document.querySelector('#live-paper-root').getBoundingClientRect().bottom,
                end: Math.min(innerHeight, document.querySelector('#main-content')?.getBoundingClientRect().bottom ?? innerHeight),
                pad, last: slots[slots.length - 1].getBoundingClientRect().bottom,
                window: innerHeight }; }"""
        )
        errors = page.lp_errors
    # Assert: the reader still runs to the end of the host's content area (the
    # paper keeps the height); scrolled to the end, the last page ends above the dock.
    assert (
        measured["root"] >= measured["end"] - 8,
        measured["pad"] >= DOCK,
        measured["last"] <= measured["window"] - DOCK + 1,
        errors,
    ) == (True, True, True, [])


def _rows(chain):
    """The rows on view, in reading order: (kind, name, font px, depth)."""
    return chain.evaluate(
        """(chain) => [...chain.querySelectorAll('.lp-chain-row')].filter((r) => r.checkVisibility())
          .map((r) => [r.querySelector('.lp-chain-kind').textContent,
            r.querySelector('.lp-chain-name').textContent,
            parseFloat(getComputedStyle(r).fontSize),
            (() => { let d = 0; for (let n = r; n && n !== chain; n = n.parentElement)
              if (n.matches('ul')) d += 1; return d; })()])"""
    )


def test_a_tagged_claim_reads_as_its_value_and_fifty_inputs_read_as_one_row(
    evidence_host, mounted_browser
):
    # Arrange
    _tall_graph(evidence_host)
    with _reader(mounted_browser, 1_440, 900, "#claim-value") as page:
        pane = page.locator("#live-paper-claims .lp-claim-detail")
        # Act
        chain = pane.locator(".lp-claim-chain")
        chain.locator(".lp-chain-stack").wait_for()
        page.wait_for_timeout(300)
        _shot(page, "claim-title-tall-graph-desktop")
        title = pane.locator(".lp-claim-detail-value").inner_text()
        description = pane.locator(".lp-claim-detail-description").inner_text()
        full = pane.locator(".lp-claim-more").text_content()
        rows = _rows(chain)
        height = chain.bounding_box()["height"]
        errors = page.lp_errors
    # Assert: value first, no tags in view, the full text kept in Details; the
    # fifty sibling inputs are one row under the claim, at page text size.
    assert (
        title.startswith("51/51 — "),
        description.startswith("E2-1 level-1 sufficiency"),
        "[" in title + description,
        LABEL in full,
        [(kind, name) for kind, name, _, _ in rows],
        min(size for _, _, size, _ in rows) >= 13,
        height < 200,
        errors,
    ) == (
        True,
        True,
        False,
        True,
        [("claim", "value"), ("inputs", f"data/*.json ({INPUTS})")],
        True,
        True,
        [],
    )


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
            """() => { const s = document.querySelector('.lp-reader-document');
              s.scrollTop = s.scrollHeight;
              const slots = document.querySelectorAll('#live-paper-pdf > *');
              return { root: document.querySelector('#live-paper-root').getBoundingClientRect().bottom,
                end: Math.min(innerHeight, document.querySelector('#main-content')?.getBoundingClientRect().bottom ?? innerHeight),
                last: slots[slots.length - 1].getBoundingClientRect().bottom,
                dock: document.body.lastElementChild.getBoundingClientRect().top,
                window: innerHeight }; }"""
        )
        errors = page.lp_errors
    # Assert: the reader runs to the bottom of the window under the floating
    # dock; scrolled to the end, the paper's last page ends above the dock's top.
    assert (
        measured["root"] >= measured["end"] - 8,
        measured["last"] <= measured["dock"] + 1,
        errors,
    ) == (True, True, [])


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


@pytest.mark.parametrize(
    ("width", "height", "device"),
    [
        pytest.param(1_440, 900, {}, id="desktop"),
        pytest.param(390, 844, {"is_mobile": True, "has_touch": True}, id="iphone"),
    ],
)
def test_the_chain_reads_claim_output_run_inputs_and_the_inputs_open_on_a_tap(
    evidence_host, mounted_browser, width, height, device
):
    # Arrange: claim <- out.csv <- run <- 24 inputs in data/.
    _wide_stacked_graph(evidence_host)
    with _reader(mounted_browser, width, height, "#claim-value", **device) as page:
        pane = page.locator("#live-paper-claims .lp-claim-detail")
        chain = pane.locator(".lp-claim-chain")
        stack = chain.locator(".lp-chain-stack")
        stack.wait_for()
        stack.evaluate(
            "e => { e.style.scrollMarginTop = '64px'; e.scrollIntoView({ block: 'start' }); }"
        )
        page.wait_for_timeout(300)
        name = "desktop" if width > 600 else "iphone13"
        _shot(page, f"claim-chain-{name}")
        before = _rows(chain)
        # Act
        if device:
            stack.tap()
        else:
            stack.click()
        opened = _rows(chain)
        _shot(page, f"claim-chain-{name}-inputs-open")
        tap = stack.bounding_box()["height"]
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
        errors = page.lp_errors
    # Assert: claim, then the output, the run and its inputs as one row, each
    # one level deeper; a tap lists the 24 inputs; text at page size; no
    # sideways scrolling on a phone.
    assert (
        [(kind, name, depth) for kind, name, _, depth in before],
        len(opened) - len(before),
        min(size for _, _, size, _ in opened) >= 13,
        tap >= 24,
        overflow,
        errors,
    ) == (
        [
            ("claim", "value", 1),
            ("output", "out.csv", 2),
            ("run", "run.csv", 3),
            ("inputs", "data/*.csv (24)", 4),
        ],
        24,
        True,
        True,
        False,
        [],
    )


FAR = "/scratch/someone/paper-runs/e5-cost/units/full-0"


def _far_inputs(host):
    """Claim "value" resting on four results kept far down an absolute path."""
    _prepare(host)
    nodes = [
        {"id": f"in{i}", "kind": "input", "label": f"{FAR}/r{i}.json"} for i in range(4)
    ]
    nodes += [
        {"id": "run", "kind": "process", "label": "scripts/sum.py"},
        {"id": "claim", "kind": "claim", "label": "value"},
    ]
    graph = host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"] = nodes
    graph["edges"] = [{"source": f"in{i}", "target": "run"} for i in range(4)] + [
        {"source": "run", "target": "claim"}
    ]
    graph.pop("rendering", None)


def test_a_group_row_shows_a_chevron_that_turns_and_a_short_path(
    evidence_host, mounted_browser
):
    # Arrange
    _far_inputs(evidence_host)
    with _reader(mounted_browser, 1_440, 900, "#claim-value") as page:
        stack = page.locator("#live-paper-claims .lp-claim-chain .lp-chain-stack")
        stack.wait_for()
        chevron = stack.locator(".lp-chain-chevron")
        before = (
            chevron.inner_text(),
            chevron.evaluate("e => getComputedStyle(e).transform"),
        )
        # Act
        stack.click()
        page.wait_for_timeout(200)
        after = chevron.evaluate("e => getComputedStyle(e).transform")
        _shot(page, "claim-chain-group-row-open")
        name = stack.locator(".lp-chain-name").inner_text()
        title = stack.get_attribute("title")
        errors = page.lp_errors
    # Assert: a chevron (not a button) that turns when the row opens; the
    # long folder shown by its last parts, whole on hover.
    assert (before, after != "none", name, title, errors) == (
        ("▸", "none"),
        True,
        "…/units/full-0/*.json (4)",
        f"{FAR}/*.json",
        [],
    )


def _small_text_drawing(host, glyph=0.045):
    """A provider drawing whose text is glyph outlines at 4.5 units (matplotlib's form)."""
    _prepare(host)
    graph = host.reports["alice"]["claims"][0]["graph"]
    width, height = 800, 1_200
    text = (
        f'<g transform="translate(40 60) scale({glyph} -{glyph})">'
        '<path d="M0 0 L100 0 L100 100 Z"/></g>'
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}"><rect x="20" y="20" width="200" height="80" '
        f'fill="#eef" stroke="#335"/>{text}</svg>'
    )
    graph["rendering"] = {
        "media_type": "image/svg+xml",
        "data": svg,
        "width": width,
        "height": height,
        "nodes": {node["id"]: [20, 20, 200, 80] for node in graph["nodes"]},
        "engine": "reference 1.0",
    }
    return 100 * glyph


def test_the_full_graph_shows_its_smallest_text_at_10px(evidence_host, mounted_browser):
    # Arrange: a drawing whose smallest text is 4.5 px at its own size.
    smallest = _small_text_drawing(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        base = page.url.split("?")[0]
        # Act
        page.goto(base + "graph.html?project=alice&claim_id=value")
        image = page.locator("#lp-dag-source img.lp-graph-image")
        image.wait_for()
        page.wait_for_function(
            "document.querySelector('#lp-dag-source img.lp-graph-image').complete"
        )
        page.wait_for_timeout(400)
        _shot(page, "graph-page-small-text")
        scale = image.evaluate(
            "img => img.getBoundingClientRect().width / img.naturalWidth"
        )
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
        errors = page.lp_errors
    # Assert: enlarged until that text is 10 px; the page itself does not
    # scroll sideways (the graph scrolls in its own viewport).
    assert (smallest * scale >= 9.9, overflow, errors) == (True, False, [])


def _wide_drawing_with_a_stack(host):
    """Claim "value" at the right of a wide drawing; three inputs stacked at its left."""
    _prepare(host)
    nodes = [
        {"id": f"in{i}", "kind": "input", "label": f"data/in{i}.csv"} for i in range(3)
    ]
    nodes += [
        {"id": "run", "kind": "process", "label": "scripts/fit.py"},
        {"id": "claim", "kind": "claim", "label": "value"},
    ]
    boxes = {f"in{i}": [20, 20, 240, 160] for i in range(3)}
    boxes.update({"run": [620, 60, 220, 60], "claim": [1080, 60, 220, 60]})
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#eef" stroke="#335"/>'
        f'<text x="{x + 8}" y="{y + 24}" font-size="12">{name}</text>'
        for name, (x, y, w, h) in (
            ("data/*.csv (3)", boxes["in0"]),
            ("scripts/fit.py", boxes["run"]),
            ("value", boxes["claim"]),
        )
    ]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1320" height="1400" '
        'viewBox="0 0 1320 1400">' + "".join(parts) + "</svg>"
    )
    graph = host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"] = nodes
    graph["edges"] = [{"source": f"in{i}", "target": "run"} for i in range(3)] + [
        {"source": "run", "target": "claim"}
    ]
    graph["rendering"] = {
        "media_type": "image/svg+xml",
        "data": svg,
        "width": 1320,
        "height": 1_400,
        "nodes": boxes,
        "engine": "reference 1.0",
        "stacks": {"stack:in": [f"in{i}" for i in range(3)]},
    }


def test_the_full_graph_on_a_phone_opens_on_the_claim_and_clears_the_dock(
    evidence_host, mounted_browser
):
    # Arrange
    _wide_drawing_with_a_stack(evidence_host)
    with _reader(mounted_browser, 390, 844, is_mobile=True, has_touch=True) as page:
        base = page.url.split("?")[0]
        # Act: open the graph page; then a host dock floats in over its bottom.
        page.goto(base + "graph.html?project=alice&claim_id=value")
        view = page.locator("#lp-dag-source[data-graph-interactive]")
        view.wait_for()
        page.wait_for_function(
            "document.querySelector('#lp-dag-source img.lp-graph-image').complete"
        )
        page.wait_for_timeout(500)
        claim = page.evaluate(
            """() => { const v = document.querySelector('#lp-dag-source').getBoundingClientRect();
              const n = document.querySelector('[data-lp-node-kind="claim"]').getBoundingClientRect();
              return n.left >= v.left - 1 && n.right <= v.right + 1; }"""
        )
        badge = page.evaluate(
            """() => { const t = document.querySelector('.lp-graph-stack-toggle').getBoundingClientRect();
              const b = document.querySelector('.lp-graph-stack-badge').getBoundingClientRect();
              return b.left >= t.left && b.right <= t.right && Math.abs((b.top + b.bottom) / 2 - t.top) <= 1; }"""
        )
        page.evaluate(
            """() => { const dock = document.createElement('nav');
              Object.assign(dock.style, { position: 'fixed', bottom: '10px', left: '50%',
                width: '120px', marginLeft: '-60px', height: '44px', background: '#333',
                zIndex: 10050 });
              document.body.append(dock); }"""
        )
        page.wait_for_timeout(600)
        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        page.wait_for_timeout(200)
        _shot(page, "graph-page-iphone13-claim-dock")
        cleared = page.evaluate(
            """() => { const dock = document.body.lastElementChild.getBoundingClientRect();
              const view = document.querySelector('#lp-dag-source').getBoundingClientRect();
              return view.bottom <= dock.top + 1; }"""
        )
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
        errors = page.lp_errors
    # Assert: the claim is in view, the badge sits on its box's top edge (within
    # its width: never cut off at the screen's side, never over a label), the graph
    # ends above the dock, and the page does not scroll sideways.
    assert (claim, badge, cleared, overflow, errors) == (True, True, True, False, [])


def test_a_claim_printed_twice_is_marked_at_both_places(evidence_host, mounted_browser):
    # Arrange: claim "value" is printed again lower on the page (a table cell);
    # the anchors list only that second place under `occurrences`.
    _prepare(evidence_host)
    registry = evidence_host.roots["alice"] / "claims.json"
    claims = json.loads(registry.read_text())
    for claim in claims["claims"]:
        if claim["claim_id"] == "value":
            claim["anchor"]["occurrences"] = [{"page": 1, "bbox": [300, 400, 340, 420]}]
    registry.write_text(json.dumps(claims))
    with _reader(mounted_browser, 1_440, 900) as page:
        marks = page.locator('#live-paper-pdf [data-overlay-id="value"]')
        page.wait_for_function(
            """document.querySelectorAll('#live-paper-pdf [data-overlay-id="value"]').length === 2"""
        )
        statuses = marks.evaluate_all("ms => ms.map((m) => m.dataset.status)")
        # Act: select the claim from its second place.
        page.mouse.move(5, 5)
        marks.nth(1).click()
        page.wait_for_function(
            "document.querySelector('#live-paper-claims .lp-claim-detail')?.dataset.claimId === 'value'"
        )
        _shot(page, "claim-printed-twice")
        errors = page.lp_errors
    # Assert: two marks with one state colour; the second place opens the claim.
    assert (len(statuses), len(set(statuses)), errors) == (2, 1, [])


@pytest.mark.parametrize(
    ("width", "height", "device"),
    [
        pytest.param(1_440, 900, {}, id="desktop"),
        pytest.param(390, 844, {"is_mobile": True, "has_touch": True}, id="iphone"),
    ],
)
def test_the_full_graph_is_drawn_from_its_data_when_no_drawing_comes(
    evidence_host, mounted_browser, width, height, device
):
    # Arrange: four results in one folder, a run and the claim; no rendering.
    _far_inputs(evidence_host)
    with _reader(mounted_browser, width, height, **device) as page:
        base = page.url.split("?")[0]
        # Act
        page.goto(base + "graph.html?project=alice&claim_id=value")
        page.locator("#lp-dag-source img.lp-graph-image").wait_for()
        page.wait_for_function(
            "document.querySelector('#lp-dag-source img.lp-graph-image').complete"
        )
        page.wait_for_timeout(500)
        name = "desktop" if width > 600 else "iphone13"
        _shot(page, f"graph-page-drawn-from-data-{name}")
        drawn = page.evaluate(
            """() => { const fig = document.querySelector('#lp-dag-source .lp-graph-figure');
              const v = document.querySelector('#lp-dag-source').getBoundingClientRect();
              const claim = document.querySelector('[data-lp-node-kind="claim"]').getBoundingClientRect();
              const img = fig.querySelector('img');
              return { engine: fig.dataset.engine,
                nodes: fig.querySelectorAll('button.lp-graph-node').length,
                stacks: [...fig.querySelectorAll('.lp-graph-stack-badge')].map((b) => b.textContent),
                scale: img.getBoundingClientRect().width / img.naturalWidth,
                claimInView: claim.left >= v.left - 1 && claim.right <= v.right + 1 }; }"""
        )
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
        errors = page.lp_errors
    # Assert: drawn here, one box per node with the four results stacked as
    # one "+4" box, its 11 px text shown at 10 px or more, the claim in view.
    assert (
        drawn["engine"],
        drawn["nodes"],
        drawn["stacks"],
        11 * drawn["scale"] >= 9.9,
        drawn["claimInView"],
        overflow,
        errors,
    ) == ("live-paper layout", 6, ["+4"], True, True, False, [])


@pytest.mark.parametrize(
    ("build", "width", "height", "device", "expected"),
    [
        pytest.param(
            _wide_drawing_with_a_stack,
            390,
            844,
            {"is_mobile": True, "has_touch": True},
            (True, False),
            id="wide-on-a-phone",
        ),
        pytest.param(
            _far_inputs, 1_440, 900, {}, (False, False), id="fits-on-a-desktop"
        ),
    ],
)
def test_the_full_graph_fades_the_side_with_more_beyond_it(
    evidence_host, mounted_browser, build, width, height, device, expected
):
    # Arrange
    build(evidence_host)
    with _reader(mounted_browser, width, height, **device) as page:
        base = page.url.split("?")[0]
        # Act
        page.goto(base + "graph.html?project=alice&claim_id=value")
        page.locator("#lp-dag-source img.lp-graph-image").wait_for()
        page.wait_for_function(
            "document.querySelector('#lp-dag-source img.lp-graph-image').complete"
        )
        page.wait_for_timeout(500)
        _shot(page, f"graph-page-edges-{width}")
        edges = page.evaluate(
            """() => { const v = document.querySelector('#lp-dag-source');
              return [v.hasAttribute('data-more-left'), v.hasAttribute('data-more-right'),
                      getComputedStyle(v).maskImage !== 'none' || getComputedStyle(v).webkitMaskImage !== 'none']; }"""
        )
        errors = page.lp_errors
    # Assert: opened on the claim, a wide graph fades the left edge (more
    # there); a graph that fits shows whole, with no fade.
    assert ((edges[0], edges[1]), edges[2], errors) == (expected, any(expected), [])
