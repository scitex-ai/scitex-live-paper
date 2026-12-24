"""A figure claim is marked by a bar on its left, in Chromium (no mocks).

A real mounted Django server and the real reader over a real PDF whose
anchors place a figure claim. The figure is not framed: its overlay runs
from the bar to the figure's right edge, so the whole figure stays the hit
area, and the bar (the overlay's ``::after``) is drawn on its left edge, in
the claim's colour, at the anchors' ``bar_x`` where the writer's PDF draws
its own bar. Without ``bar_x`` the bar sits a little left of the figure.
Selecting the figure thickens the bar and tints the figure.
"""

from __future__ import annotations

import hashlib
import json
import shutil

import pytest

from .test_evidence_pages import evidence_host, with_files  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import TWELVE_PAGES, _reader, _shot

FIGURE_BOX = [150, 400, 450, 600]
BAR_X = 120.0

#: The figure overlay's box and its bar, relative to its page, in CSS px.
OVERLAY = """(id) => {
  const el = document.querySelector(`.lp-rich-overlay[data-overlay-id="${id}"]`);
  const page = el.closest('.lp-pdf-page-slot') || el.parentElement;
  const box = el.getBoundingClientRect();
  const origin = page.getBoundingClientRect();
  const style = getComputedStyle(el);
  const bar = getComputedStyle(el, '::after');
  // The verified mark colour of the current theme, resolved like the bar's.
  const probe = document.createElement('i');
  probe.style.background = 'var(--lp-mark-verified)';
  el.append(probe);
  const verified = getComputedStyle(probe).backgroundColor;
  probe.remove();
  return {
    verified,
    left: box.left - origin.left, width: box.width, height: box.height,
    appearance: el.dataset.appearance,
    border: ['Top', 'Right', 'Bottom', 'Left'].map((s) => parseFloat(style[`border${s}Width`])),
    outline: style.outlineStyle,
    background: style.backgroundColor,
    barWidth: parseFloat(bar.width), barHeight: parseFloat(bar.height),
    barLeft: parseFloat(bar.left), barColor: bar.backgroundColor,
    pageWidth: origin.width,
  };
}"""


def _figure_paper(host, *, bar_x):
    root = host.roots["alice"]
    shutil.copyfile(TWELVE_PAGES, root / "manuscript.pdf")
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"] = [
        dict(
            claims["claims"][0],
            claim_id="fig:bar",
            claim_type="figure",
            status="verified",
        )
    ]
    registry.write_text(json.dumps(claims))
    anchor = {"page": 1, "bbox": FIGURE_BOX, "kind": "figure"}
    if bar_x is not None:
        anchor["bar_x"] = bar_x
    (root / "pdf-anchors.json").write_text(
        json.dumps(
            {
                "pdf_sha256": hashlib.sha256(TWELVE_PAGES.read_bytes()).hexdigest(),
                "anchors": {"fig:bar": anchor},
            }
        )
    )
    with_files(host)


@pytest.fixture
def bar(evidence_host, mounted_browser):  # noqa: F811
    _figure_paper(evidence_host, bar_x=BAR_X)
    with _reader(mounted_browser, 1280, 900) as page:
        page.wait_for_selector('.lp-rich-overlay[data-overlay-id="fig:bar"][data-status="verified"]')
        _shot(page, "figure-bar")
        yield page.evaluate(OVERLAY, "fig:bar")


@pytest.fixture
def selected(evidence_host, mounted_browser):  # noqa: F811
    _figure_paper(evidence_host, bar_x=BAR_X)
    with _reader(mounted_browser, 1280, 900) as page:
        overlay = page.locator('.lp-rich-overlay[data-overlay-id="fig:bar"]')
        overlay.click()
        page.wait_for_function(
            """() => document.querySelector('.lp-rich-overlay[data-overlay-id="fig:bar"]')
                 ?.matches('[aria-current="true"], [aria-expanded="true"]')"""
        )
        page.mouse.move(1, 1)
        _shot(page, "figure-bar-selected")
        yield page.evaluate(OVERLAY, "fig:bar")


@pytest.fixture
def fallback(evidence_host, mounted_browser):  # noqa: F811
    _figure_paper(evidence_host, bar_x=None)
    with _reader(mounted_browser, 1280, 900) as page:
        page.wait_for_selector('.lp-rich-overlay[data-overlay-id="fig:bar"]')
        yield page.evaluate(OVERLAY, "fig:bar")


def _scale(box):
    """CSS px per PDF point, from the overlay's width (bar to figure right)."""
    return box["width"] / (FIGURE_BOX[2] - BAR_X)


def test_figure_claim_is_a_region_overlay(bar):
    # Arrange
    # Act
    appearance = bar["appearance"]
    # Assert
    assert appearance == "region"


def test_figure_claim_has_no_frame(bar):
    # Arrange
    # Act
    borders = bar["border"]
    # Assert
    assert borders == [0, 0, 0, 0]


def test_figure_overlay_starts_at_the_pdf_bar(bar):
    # Arrange
    scale = _scale(bar)
    # Act
    left = bar["left"]
    # Assert
    assert abs(left - BAR_X * scale) < 1.5


def test_bar_is_centred_on_the_overlay_left_edge(bar):
    # Arrange
    # Act
    centre = bar["barLeft"] + bar["barWidth"] / 2
    # Assert
    assert abs(centre) < 0.5


def test_bar_spans_the_figure_height(bar):
    # Arrange
    # Act
    ratio = bar["barHeight"] / bar["height"]
    # Assert
    assert ratio == pytest.approx(1, abs=0.01)


def test_bar_has_the_value_underline_weight(bar):
    # Arrange
    # Act
    width = bar["barWidth"]
    # Assert
    assert width == 2


def test_bar_has_the_verified_colour(bar):
    # Arrange
    # Act
    colour = bar["barColor"]
    # Assert
    assert colour == bar["verified"]


def test_unselected_figure_is_not_tinted(bar):
    # Arrange
    # Act
    background = bar["background"]
    # Assert
    assert background in ("rgba(0, 0, 0, 0)", "transparent")


def test_selected_figure_has_a_thicker_bar(selected):
    # Arrange
    # Act
    width = selected["barWidth"]
    # Assert
    assert width == 4


def test_selected_figure_is_lightly_tinted(selected):
    # Arrange
    # Act
    background = selected["background"]
    # Assert
    assert background not in ("rgba(0, 0, 0, 0)", "transparent")


def test_without_bar_x_the_bar_sits_just_left_of_the_figure(fallback):
    # Arrange
    scale = fallback["width"] / (FIGURE_BOX[2] - FIGURE_BOX[0] + 4)
    # Act
    left = fallback["left"]
    # Assert
    assert abs(left - (FIGURE_BOX[0] - 4) * scale) < 1.5
