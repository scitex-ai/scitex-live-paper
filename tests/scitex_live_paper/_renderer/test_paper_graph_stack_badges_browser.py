"""A stacked box's "+n" badge never covers a label, at any size (real browser).

WHY THIS FILE EXISTS. In the claim panel the evidence graph is drawn small;
the "+n" badges of stacked sibling files kept their full size at the box's
top left, so they covered the boxes' titles. The badge now sits centred on
the box's top edge, sized with the drawing, and the layout leaves room for
it above the title. Drawn here by the real graph-layout.js + graph-figure.js
on a blank page, at a panel's width and at a wide one; skips cleanly without
Playwright/Chromium (the CI browser leg sets ``LP_REQUIRE_BROWSER=1``).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright import sync_api
else:
    sync_api = pytest.importorskip("playwright.sync_api")

ASSETS = Path(__file__).resolve().parents[3] / "src/scitex_live_paper/_renderer/assets"

#: One run reading two groups of sibling inputs and writing the claim's source.
GRAPH = {
    "nodes": [
        {
            "id": "p",
            "kind": "process",
            "label": "run",
            "script": {"file": "scripts/run.py"},
        },
        *[
            {"id": f"a{i}", "kind": "input", "label": f"data/raw/a{i}.csv"}
            for i in range(5)
        ],
        *[
            {"id": f"c{i}", "kind": "input", "label": f"config/c{i}.yaml"}
            for i in range(3)
        ],
        {"id": "o", "kind": "output", "label": "results/table.csv"},
        {"id": "claim", "kind": "claim", "label": "value"},
    ],
    "edges": [
        *[{"source": f"a{i}", "target": "p"} for i in range(5)],
        *[{"source": f"c{i}", "target": "p"} for i in range(3)],
        {"source": "p", "target": "o"},
        {"source": "o", "target": "claim"},
    ],
}

#: Where each stack's badge and title are, in page pixels.
MEASURE = """(graph) => {
  const G = window.LivePaperGraphFigure;
  const drawing = G.layout(graph);
  const built = G.build(drawing, {});
  document.getElementById('host').append(built.root);
  const scale = built.root.getBoundingClientRect().width / drawing.width;
  return drawing.stacks.map((stack) => {
    const holder = built.root.querySelector(`[data-stack-id="${stack.id}"]`);
    const badge = holder.querySelector('.lp-graph-stack-badge').getBoundingClientRect();
    const box = holder.getBoundingClientRect();
    // The title's first glyph row: the layout's BADGE_ROOM + padding (24
    // drawing units) below the box's top edge, at the least.
    return {
      badge_bottom: badge.bottom - box.top,
      title_top: 24 * scale,
      visible: badge.height > 0 && badge.width > 0,
      text: holder.querySelector('.lp-graph-stack-badge').textContent,
    };
  });
}"""


@pytest.fixture(scope="module")
def browser():
    pw = sync_api.sync_playwright().start()
    try:
        try:
            b = pw.chromium.launch()
        except Exception as exc:  # no browser build installed
            reason = f"no Chromium for Playwright: {str(exc).splitlines()[0]}"
            if os.environ.get("LP_REQUIRE_BROWSER") == "1":
                pytest.fail(reason)
            pytest.skip(reason)
        yield b
        b.close()
    finally:
        pw.stop()


@pytest.mark.parametrize("width", [260, 1400])
def test_stack_badges_sit_above_the_box_titles(browser, width):
    # Arrange
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    page.set_content(f'<div id="host" style="width:{width}px"></div>')
    for name in ("graph-figure.js", "graph-layout.js"):
        page.add_script_tag(content=(ASSETS / name).read_text())
    # Act
    stacks = page.evaluate(MEASURE, GRAPH)
    page.close()
    # Assert: every badge is drawn and ends above its box's title
    assert [
        (s["text"], s["visible"], s["badge_bottom"] <= s["title_top"]) for s in stacks
    ] == [("+5", True, True), ("+3", True, True)]
