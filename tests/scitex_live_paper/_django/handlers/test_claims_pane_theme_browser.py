"""The claims pane keeps one theme, in Chromium (no mocks).

An embedding page has none of the shared colour tokens. The tabs, the search
field and the rows then fell back to their light defaults, white boxes in a dark
pane. Every surface of the pane has to belong to the pane's own theme, and its
text has to be readable on it.
"""

from __future__ import annotations

import pytest

from .test_claims_marks_browser import _value_paper
from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

#: Surfaces (opaque backgrounds) and texts of the pane, as painted on a canvas.
SURFACES = """() => {
  const canvas = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = (css) => {
    canvas.clearRect(0, 0, 1, 1); canvas.fillStyle = css; canvas.fillRect(0, 0, 1, 1);
    return [...canvas.getImageData(0, 0, 1, 1).data];
  };
  const luminance = ([r, g, b]) => [r, g, b].map((v) => v / 255)
    .map((v) => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const pane = document.getElementById('live-paper-claims');
  const behind = (node) => {
    for (let n = node; n; n = n.parentElement) {
      const c = rgba(getComputedStyle(n).backgroundColor);
      if (c[3] > 250) return luminance(c);
    }
    return 1;
  };
  const name = (n) => n.id || n.className || n.tagName;
  const seen = [pane, ...pane.querySelectorAll('.stx-content-tabs, .stx-content-tabs__tab, input, select, button, li')]
    .filter((n) => n.checkVisibility() && n.getClientRects().length);
  return seen.map((n) => {
    const text = luminance(rgba(getComputedStyle(n).color)), back = behind(n);
    return { name: String(name(n)), back,
      contrast: (Math.max(text, back) + 0.05) / (Math.min(text, back) + 0.05) };
  });
}"""


#: The tabs above the pane that are cut off, and how far their row scrolls sideways.
TABS = """() => {
  const row = document.querySelector('.lp-claims-tabs');
  const edge = row.getBoundingClientRect().right;
  return { hidden: [...row.children].filter((t) => t.getBoundingClientRect().right > edge + 1).length,
    scroll: row.scrollWidth - row.clientWidth };
}"""


def _surfaces(host, browser, theme):
    _value_paper(host, "verified")
    with _reader(browser, 1280, 900, "&embed=1", color_scheme=theme) as page:
        page.wait_for_selector('.lp-rich-overlay[data-overlay-id="val:one"]')
        _shot(page, f"pane-embedded-{theme}")
        return page.evaluate(SURFACES)


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_surface_of_the_embedded_pane_has_the_theme(evidence_host, mounted_browser, theme):  # noqa: F811
    # Arrange
    host = evidence_host
    # Act
    surfaces = _surfaces(host, mounted_browser, theme)
    # Assert
    assert [s["name"] for s in surfaces if (s["back"] > 0.18) is (theme == "dark")] == []


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_text_of_the_embedded_pane_is_readable(evidence_host, mounted_browser, theme):  # noqa: F811
    # Arrange
    host = evidence_host
    # Act
    surfaces = _surfaces(host, mounted_browser, theme)
    # Assert
    assert [(s["name"], round(s["contrast"], 1)) for s in surfaces if s["contrast"] < 4.5] == []


def test_all_tabs_of_a_narrow_pane_are_in_view(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _value_paper(evidence_host, "verified")
    size = (1070, 580)  # the pane inside another app, 2026-12-23
    # Act
    with _reader(mounted_browser, *size, "&embed=1", color_scheme="dark", locale="ja-JP") as page:
        page.wait_for_selector('.lp-rich-overlay[data-overlay-id="val:one"]')
        _shot(page, "pane-embedded-narrow-ja")
        tabs = page.evaluate(TABS)
    # Assert
    assert tabs == {"hidden": 0, "scroll": 0}


def test_the_time_of_the_last_check_is_no_warning(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _value_paper(evidence_host, "verified")
    colours = """() => {
      const muted = document.getElementById('live-paper-claims').appendChild(document.createElement('i'));
      muted.style.color = 'var(--lp-muted)';
      return [document.querySelector('.lp-live-recheck-when'), muted].map((n) => getComputedStyle(n).color);
    }"""
    # Act
    with _reader(mounted_browser, 1280, 900, "&embed=1", color_scheme="dark") as page:
        page.wait_for_selector(".lp-live-recheck-when")
        when, muted = page.evaluate(colours)
    # Assert
    assert when == muted


#: The same measure for the evidence card of a claim's graph page.
CARD = SURFACES.replace(
    "document.getElementById('live-paper-claims')", "document.querySelector('.lp-claim-evidence')"
).replace("'.stx-content-tabs, .stx-content-tabs__tab, input, select, button, li'", "'strong, a, p, code, summary'")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_text_of_the_graph_page_card_is_readable(evidence_host, mounted_browser, theme):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1280, 900, color_scheme=theme) as page:
        base = page.url.split("?")[0]
        # Act
        page.goto(base + "graph.html?project=alice&claim_id=value")
        page.locator(".lp-claim-evidence").wait_for()
        _shot(page, f"graph-card-{theme}")
        texts = page.evaluate(CARD)
    # Assert
    assert [(s["name"], round(s["contrast"], 1)) for s in texts if s["contrast"] < 4.5] == []


@pytest.mark.parametrize(("theme", "backdrop"), [("dark", "brightness(1.8)"), ("light", "none")])
def test_a_marked_number_is_brightened_on_the_dark_page_only(evidence_host, mounted_browser, theme, backdrop):  # noqa: F811
    # Arrange
    _value_paper(evidence_host, "verified")
    mark = '.lp-rich-overlay[data-overlay-id="val:one"]'
    # Act
    with _reader(mounted_browser, 1280, 900, "&embed=1", color_scheme=theme) as page:
        page.wait_for_selector(mark)
        found = page.locator(mark).evaluate("node => getComputedStyle(node).backdropFilter")
    # Assert
    assert found == backdrop
