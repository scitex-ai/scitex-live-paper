"""A claim's evidence reads as a few sentences, on a desktop and a phone (no mocks).

A real mounted Django server and the real reader over a real evidence report:
the selected claim shows its value and where it appears, the verdict as one
sentence, the source file and its evidence chain as text that fits its pane,
the failing step marked; nothing else is open
(one collapsed Details), there are no zoom or download buttons, and no raw
`|code|` or JSON in the visible text. The claim's graph page reads the same
way, without the producer footer.
"""

from __future__ import annotations

import pytest

from .test_claims_evidence_panel_browser import _prepare
from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

#: The visible text of an element: what a reader sees (closed Details excluded).
VISIBLE = "element => element.innerText"

SIZES = [
    pytest.param(1_440, 900, {}, "desktop", id="desktop"),
    pytest.param(390, 844, {"is_mobile": True, "has_touch": True}, "phone", id="phone"),
]


@pytest.mark.parametrize(("width", "height", "device", "name"), SIZES)
def test_the_selected_claim_reads_as_a_few_sentences(
    evidence_host, mounted_browser, width, height, device, name
):
    # Arrange: the claim "value" (not supported, with the provider's drawing).
    _prepare(evidence_host)
    with _reader(mounted_browser, width, height, "#claim-value", **device) as page:
        pane = page.locator("#live-paper-claims .lp-claim-detail")
        # Act: the deep link opens the claim; its chain is listed.
        pane.locator(".lp-claim-dag .lp-claim-chain").wait_for()
        page.wait_for_timeout(400)
        pane.scroll_into_view_if_needed()
        _shot(page, f"claim-detail-{name}")
        text = pane.evaluate(VISIBLE)
        verdict = pane.locator(".lp-evidence-state").inner_text()
        details_open = pane.locator(".lp-claim-more").get_attribute("open")
        buttons = page.locator(
            ".lp-graph-controls button, .lp-pdf-enlarge, [data-pdf-zoom]"
        ).count()
        graph = pane.locator(".lp-claim-chain").bounding_box()
        chain = pane.locator(".lp-claim-chain .lp-chain").bounding_box()
        failed = pane.locator(
            ".lp-chain-row[data-state='failed'] .lp-chain-icon"
        ).all_inner_texts()
        errors = page.lp_errors
    # Assert: the chain fits its pane and marks the failing step.
    assert (
        verdict.startswith("✗ Not supported: "),
        details_open,
        buttons,
        "|" in text,
        "{" in text,
        chain["width"] <= graph["width"] + 1,
        bool(failed) and set(failed) == {"✗"},
        errors,
    ) == (True, None, 0, False, False, True, True, [])


@pytest.mark.parametrize(("width", "height", "device", "name"), SIZES)
def test_the_graph_page_reads_as_a_few_sentences(
    evidence_host, mounted_browser, width, height, device, name
):
    # Arrange
    with _reader(mounted_browser, width, height, **device) as page:
        base = page.url.split("?")[0]
        # Act
        page.goto(base + "graph.html?project=alice&claim_id=value")
        page.locator("#lp-dag-source img.lp-graph-image").wait_for()
        page.wait_for_timeout(400)
        _shot(page, f"graph-page-{name}")
        text = page.locator("main").evaluate(VISIBLE)
        footer = page.locator("footer").count()
        details_open = page.locator(".lp-claim-evidence-more").get_attribute("open")
        buttons = page.locator(".lp-graph-controls button").count()
        viewport = page.locator("#lp-dag-source").bounding_box()
        figure = page.locator("#lp-dag-source .lp-graph-figure").bounding_box()
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
    # Assert: no footer, no internals in view, the graph within its pane.
    assert (
        footer,
        details_open,
        buttons,
        "pruned graph" in text,
        "|" in text,
        figure["width"] <= viewport["width"] + 1,
        overflow,
    ) == (0, None, 0, False, False, True, False)
