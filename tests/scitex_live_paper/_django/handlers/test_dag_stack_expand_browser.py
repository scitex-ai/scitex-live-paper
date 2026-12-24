"""Stacked files of a claim's evidence open and close in the pane (no mocks).

An evidence provider may draw sibling files as ONE box ("data/raw/*.csv (5)")
while the graph keeps every file as its own node (``rendering.stacks``,
contract 1.4.0). The pane shows the claim's chain as text (evidence-chain.js)
with such files as one row: a click, a tap, Enter or Space lists the members
below it, one node row each, and closes them again; the right-click menu opens
or closes them all. Nothing is asked of the server. The drawing itself, with
its own stack toggles, is on the full graph page (graph-figure.js, tested here
on a blank page). A real mounted Django server, the real reader and a
synthetic graph.
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from .test_claims_evidence_panel_browser import _prepare
from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_pdf_reader_pages_browser import _reader, _shot

if os.environ.get("LP_REQUIRE_BROWSER") == "1":
    from playwright.sync_api import sync_playwright
else:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

GRAPH_FIGURE_JS = (
    Path(__file__).resolve().parents[4]
    / "src/scitex_live_paper/_renderer/assets/graph-figure.js"
)
RAW = [f"data/raw/{name}.csv" for name in "abcde"]
FIGURES = [f"figures/fig{i}.png" for i in (1, 2, 3)]
PANE = "#live-paper-claims .lp-claim-detail .lp-claim-chain"
RAW_STACK = '.lp-chain-stack[data-stack="stack:f1"]'


@pytest.fixture(scope="module")
def stack_browser():
    """Chromium plus Playwright's "iPhone 13" descriptor."""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Exception as error:
            if os.environ.get("LP_REQUIRE_BROWSER") == "1":
                raise
            pytest.skip(f"Chromium unavailable: {str(error).splitlines()[0]}")
        try:
            yield browser, dict(playwright.devices["iPhone 13"])
        finally:
            browser.close()


def _digest(text):
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()


def stacked_graph():
    """A run reading five raw tables and writing three figures, each set stacked."""
    nodes = [
        {
            "id": "p",
            "kind": "process",
            "label": "run-1",
            "script": {"file": "scripts/plot.py", "hash": _digest("plot")},
        }
    ]
    nodes += [
        {"id": f"r{i}", "kind": "input", "label": p, "hash": _digest(p)}
        for i, p in enumerate(RAW)
    ]
    nodes += [
        {"id": f"f{i}", "kind": "output", "label": p, "hash": _digest(p)}
        for i, p in enumerate(FIGURES)
    ]
    nodes.append({"id": "claim", "kind": "claim", "label": "value"})
    edges = [
        {"source": f"r{i}", "target": "p", "kind": "input"} for i in range(len(RAW))
    ]
    edges += [
        {"source": "p", "target": f"f{i}", "kind": "output"}
        for i in range(len(FIGURES))
    ]
    edges.append({"source": "f0", "target": "claim", "kind": "supports"})
    raw_box, run_box, fig_box, claim_box = (
        [20, 40, 190, 130],
        [270, 80, 150, 50],
        [480, 20, 200, 110],
        [500, 170, 160, 44],
    )

    def box(b, title, lines=()):
        x, y, w, h = b
        text = [
            f'<text x="{x + 8}" y="{y + 18}" font-size="12" font-weight="600">{escape(title)}</text>'
        ]
        text += [
            f'<text x="{x + 8}" y="{y + 36 + 15 * i}" font-size="11">{escape(t)}</text>'
            for i, t in enumerate(lines)
        ]
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#eef3fb" stroke="#335"/>'
            + "".join(text)
        )

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 230" width="700" height="230" '
        'font-family="sans-serif">'
        '<path d="M210 105 L270 105 M420 105 L480 75 M580 130 L580 170" stroke="#335" fill="none"/>'
        + box(
            raw_box,
            "data/raw/*.csv (5)",
            [*(p.rsplit("/", 1)[1] for p in RAW[:4]), "+1 more"],
        )
        + box(run_box, "scripts/plot.py")
        + box(fig_box, "figures/*.png (3)", [p.rsplit("/", 1)[1] for p in FIGURES])
        + box(claim_box, "claim value")
        + "</svg>"
    )
    boxes = {"p": run_box, "claim": claim_box}
    boxes.update({f"r{i}": raw_box for i in range(len(RAW))})
    boxes.update({f"f{i}": fig_box for i in range(len(FIGURES))})
    rendering = {
        "media_type": "image/svg+xml",
        "data": svg,
        "width": 700,
        "height": 230,
        "nodes": boxes,
        "engine": "synthetic 1",
        "stacks": {
            "stack:f1": [f"r{i}" for i in range(len(RAW))],
            "stack:f2": [f"f{i}" for i in range(len(FIGURES))],
        },
    }
    return {"nodes": nodes, "edges": edges, "rendering": rendering}


def _stacked(host):
    """Claim "value" (and a second claim, "later") with the stacked graph."""
    _prepare(host)
    host.reports["alice"]["claims"][0]["graph"] = stacked_graph()


def _graph(page):
    pane = page.locator(PANE)
    pane.locator(".lp-chain-stack").first.wait_for()
    return pane


def _menu(page, name):
    """Choose *name* in the chain's right-click menu."""
    box = page.locator(PANE).bounding_box()
    page.mouse.click(box["x"] + 8, box["y"] + box["height"] - 8, button="right")
    page.get_by_role("menuitem", name=name).click()


def _shown(pane):
    """The members on view, by their path, per stacked row."""
    return pane.evaluate("""pane => [...pane.querySelectorAll('.lp-chain-stack-item')].map((stack) =>
      [...stack.querySelectorAll('.lp-graph-node')].filter((b) => b.checkVisibility())
        .map((b) => b.title))""")


def test_clicking_a_stacked_node_lists_its_members_and_clicking_again_closes_it(
    evidence_host, stack_browser
):
    # Arrange
    browser, _ = stack_browser
    _stacked(evidence_host)
    with _reader(browser, 1_400, 900, "#claim-value") as page:
        pane = _graph(page)
        toggle = pane.locator(RAW_STACK)
        before = _shown(pane)
        # Act
        toggle.click()
        opened = _shown(pane)
        _shot(page, "stack-desktop-expanded")
        toggle.click()
        closed = _shown(pane)
        _shot(page, "stack-desktop-collapsed")
        errors = page.lp_errors
    # Assert: only the raw tables are stacked on the claim's path (the claim
    # rests on one figure, which is a plain row).
    assert (before, opened, closed, errors) == ([[]], [RAW], [[]], [])


def test_a_member_opens_like_any_other_node(evidence_host, stack_browser):
    # Arrange
    browser, _ = stack_browser
    _stacked(evidence_host)
    with _reader(browser, 1_400, 900, "#claim-value") as page:
        pane = _graph(page)
        pane.locator(RAW_STACK).click()
        member = pane.get_by_role("button", name=re.compile(r"^Input data.raw.b\.csv"))
        # Act
        member.click()
        state = (
            member.get_attribute("aria-pressed"),
            member.get_attribute("data-graph-kind"),
            member.get_attribute("title"),
        )
        errors = page.lp_errors
    # Assert: selected, typed and labelled as a node, its path on hover.
    assert (state, errors) == (("true", "input", RAW[1]), [])


def test_enter_and_space_open_and_close_a_focused_stack(evidence_host, stack_browser):
    # Arrange
    browser, _ = stack_browser
    _stacked(evidence_host)
    with _reader(browser, 1_400, 900, "#claim-value") as page:
        toggle = _graph(page).locator(RAW_STACK)
        toggle.focus()
        # Act
        page.keyboard.press("Enter")
        after_enter = toggle.get_attribute("aria-expanded")
        page.keyboard.press("Tab")
        first_member = page.evaluate("document.activeElement.dataset.nodeId")
        toggle.focus()
        page.keyboard.press("Space")
        after_space = toggle.get_attribute("aria-expanded")
    # Assert: Enter opens, Tab reaches the first member, Space closes.
    assert (after_enter, first_member, after_space) == ("true", "r0", "false")


def test_the_graph_menu_expands_and_collapses_all_stacks(evidence_host, stack_browser):
    # Arrange
    browser, _ = stack_browser
    _stacked(evidence_host)
    with _reader(browser, 1_400, 900, "#claim-value") as page:
        pane = _graph(page)
        # Act
        _menu(page, "Expand all stacks")
        expanded = _shown(pane)
        _menu(page, "Collapse all")
        collapsed = _shown(pane)
        errors = page.lp_errors
    # Assert
    assert (expanded, collapsed, errors) == ([RAW], [[]], [])


def test_open_stacks_stay_open_while_the_reader_is_open(evidence_host, stack_browser):
    # Arrange: open a stack, then view another claim and come back.
    browser, _ = stack_browser
    _stacked(evidence_host)
    with _reader(browser, 1_400, 900, "#claim-value") as page:
        _graph(page).locator(RAW_STACK).click()
        # Act
        page.evaluate("location.hash = '#claim-later'")
        page.wait_for_function("!document.querySelector('.lp-chain-stack')")
        page.evaluate("location.hash = '#claim-value'")
        shown = _shown(_graph(page))
    # Assert
    assert shown == [RAW]


def test_the_toggle_state_is_kept_per_state_key(stack_browser):
    # Arrange: graph-figure.js alone, on a blank page.
    browser, _ = stack_browser
    page = browser.new_page()
    page.add_script_tag(path=str(GRAPH_FIGURE_JS))
    drawing = {
        "src": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 4'/%3E",
        "width": 10,
        "height": 4,
        "nodes": [
            {"id": i, "index": n, "box": [0, 0, 4, 2], "label": "Input " + i, "text": i}
            for n, i in enumerate(["a", "b"])
        ],
        "stacks": [{"id": "s", "box": [0, 0, 4, 2], "members": ["a", "b"]}],
    }
    # Act: open in one figure, then build it again with the same / another key.
    states = page.evaluate(
        """(drawing) => {
      const build = (key) => window.LivePaperGraphFigure.build(drawing, { stateKey: key }).root;
      const state = (root) => root.querySelector('.lp-graph-stack-toggle').getAttribute('aria-expanded');
      const first = build('k');
      first.querySelector('.lp-graph-stack-toggle').click();
      const opened = state(first);
      const again = state(build('k'));
      const other = state(build('other'));
      first.querySelector('.lp-graph-stack-toggle').click();
      return [opened, again, other, state(build('k'))];
    }""",
        drawing,
    )
    page.close()
    # Assert
    assert states == ["true", "true", "false", "false"]


def test_a_graph_without_stacks_is_unchanged(evidence_host, stack_browser):
    # Arrange: the provider's ordinary drawing, no stacks.
    browser, _ = stack_browser
    _prepare(evidence_host)
    with _reader(browser, 1_400, 900, "#claim-value") as page:
        pane = page.locator(PANE)
        pane.locator(".lp-graph-node").first.wait_for()
        # Act
        box = pane.bounding_box()
        page.mouse.click(box["x"] + 8, box["y"] + box["height"] - 8, button="right")
        items = page.get_by_role("menuitem").all_inner_texts()
        toggles = pane.locator(".lp-chain-stack").count()
    # Assert
    assert (toggles, any("stack" in item.lower() for item in items)) == (0, False)


def test_a_stack_opens_on_a_phone(evidence_host, stack_browser):
    # Arrange
    browser, iphone = stack_browser
    viewport = iphone.pop("viewport")
    iphone.pop("default_browser_type", None)
    _stacked(evidence_host)
    with _reader(
        browser, viewport["width"], viewport["height"], "#claim-value", **iphone
    ) as page:
        pane = _graph(page)
        pane.evaluate(
            "e => { e.style.scrollMarginTop = '64px'; e.scrollIntoView({ block: 'start' }); }"
        )
        _shot(page, "stack-iphone13-collapsed")
        # Act
        pane.locator(RAW_STACK).tap()
        shown = _shown(pane)
        pane.locator(RAW_STACK).evaluate(
            "e => { e.style.scrollMarginTop = '64px'; e.scrollIntoView({ block: 'start' }); }"
        )
        _shot(page, "stack-iphone13-expanded")
        errors = page.lp_errors
    # Assert
    assert (shown, errors) == ([RAW], [])


GRAPH_LAYOUT_JS = GRAPH_FIGURE_JS.with_name("graph-layout.js")


def test_sibling_files_group_by_folder_then_by_name_across_folders(stack_browser):
    # Arrange: graph-figure.js + graph-layout.js alone, on a blank page. A run
    # reads three scripts in one folder, two configs in another, and twelve
    # result files each in its own run folder.
    browser, _ = stack_browser
    page = browser.new_page()
    page.add_script_tag(path=str(GRAPH_FIGURE_JS))
    page.add_script_tag(path=str(GRAPH_LAYOUT_JS))
    items = [{"id": f"s{i}", "kind": "input", "text": f"scripts/eval/s{i}.py"} for i in range(3)]
    items += [{"id": f"c{i}", "kind": "input", "text": f"config/c{i}.yaml"} for i in range(2)]
    items += [
        {"id": f"r{i}", "kind": "input", "text": f"runs/units/run{i:02d}/result.json"}
        for i in range(12)
    ]
    # Act
    groups = page.evaluate(
        "(items) => window.LivePaperGraphFigure.groupSiblings(items, 8)"
        ".map((g) => [g.label, g.members.length])",
        items,
    )
    page.close()
    # Assert: folders first; then the single result files merge by name.
    assert groups == [
        ["scripts/eval/*.py", 3],
        ["config/*.yaml", 2],
        ["runs/units/**/result.json", 12],
    ]
