"""Run claim-legend.js's Key credit line with Node and a minimal element stub."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
MODULE = (
    Path(__file__).resolve().parents[2]
    / "src/scitex_live_paper/_django/static/live_paper/js/claim-legend.js"
)
# Just enough of the DOM for applyClaimLegend: the Key's <ul>, its rows, and
# the elements the credit line is built from. Prints the <ul>'s extra items.
SCRIPT = """
class El {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.className = ''; this.textContent = '';
    this.attrs = {}; this.style = { vars: {}, setProperty(k, v) { this.vars[k] = v; } };
  }
  setAttribute(k, v) { this.attrs[k] = v; }
  append(...kids) {
    for (const k of kids) {
      if (typeof k === 'string') { this.textContent += k; continue; }
      k.parent = this; this.children.push(k);
    }
  }
  remove() { const s = this.parent.children; s.splice(s.indexOf(this), 1); }
  querySelector(sel) {
    if (sel === '.lp-claim-legend ul') return list;
    if (sel === '.lp-claim-legend-attribution')
      return this.children.find((c) => c.className === 'lp-claim-legend-attribution') ?? null;
    return null;
  }
}
globalThis.document = { createElement: (tag) => new El(tag), getElementById: () => null, documentElement: { lang: 'en' } };
const list = new El('ul');
const root = new El('div');
root.style = { setProperty() {} };
// From its file, so its own imports (./i18n.js) resolve.
const { applyClaimLegend } = await import(new URL('file://' + process.argv[1]).href);
for (const legend of JSON.parse(process.argv[2])) applyClaimLegend(root, legend);
process.stdout.write(JSON.stringify(list.children.map((li) => ({
  className: li.className,
  tag: li.children[0].tagName,
  text: li.children[0].textContent,
  href: li.children[0].href ?? null,
  rel: li.children[0].rel ?? null,
  icon: li.children[0].children.map((m) => [m.className, m.style.vars['--lp-attribution-icon']])[0] ?? null,
  address: li.children[1] ? [li.children[1].className, li.children[1].textContent] : null,
}))));
"""

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(*legends):
    command = [
        NODE,
        "--input-type=module",
        "-e",
        SCRIPT,
        str(MODULE),
        json.dumps(legends),
    ]
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=10, check=True
    )
    return json.loads(completed.stdout)


ATTRIBUTION = {"text": "Marks provided by Tool v1", "url": "https://example.org/tool"}


def test_the_key_ends_with_the_bundles_credit_line_as_a_link():
    # Arrange
    legend = {"attribution": ATTRIBUTION}
    # Act
    items = run(legend)
    # Assert
    assert items == [
        {
            "className": "lp-claim-legend-attribution",
            "tag": "a",
            "text": "Marks provided by Tool v1",
            "href": "https://example.org/tool",
            "rel": "noopener noreferrer",
            "icon": None,
            "address": None,
        }
    ]


ICON = (
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciLz4="
)


def test_an_inline_svg_icon_is_drawn_as_a_mask_before_the_text():
    # Arrange
    legend = {"attribution": dict(ATTRIBUTION, icon=ICON)}
    # Act
    items = run(legend)
    # Assert
    assert items[0]["icon"] == ["lp-claim-legend-attribution-icon", f'url("{ICON}")']


def test_a_remote_icon_address_is_not_used():
    # Arrange
    legend = {"attribution": dict(ATTRIBUTION, icon="https://example.org/x.svg")}
    # Act
    items = run(legend)
    # Assert
    assert items[0]["icon"] is None


def test_a_bundle_without_attribution_adds_nothing_to_the_key():
    # Arrange
    legend = {"statuses": []}
    # Act
    items = run(legend)
    # Assert
    assert items == []


def test_a_non_https_link_shows_the_text_without_a_link():
    # Arrange
    legend = {"attribution": {"text": "Provided by X", "url": "javascript:alert(1)"}}
    # Act
    items = run(legend)
    # Assert
    assert [(i["tag"], i["text"], i["href"]) for i in items] == [
        ("span", "Provided by X", None)
    ]


def test_applying_the_legend_twice_keeps_one_credit_line():
    # Arrange
    legend = {"attribution": ATTRIBUTION}
    # Act
    items = run(legend, legend)
    # Assert
    assert len(items) == 1


def test_the_short_address_follows_the_credit_as_small_text():
    # Arrange
    legend = {"attribution": dict(ATTRIBUTION, address="github.com/org/tool")}
    # Act
    items = run(legend)
    # Assert
    assert items[0]["address"] == ["lp-claim-legend-attribution-address", "github.com/org/tool"]
