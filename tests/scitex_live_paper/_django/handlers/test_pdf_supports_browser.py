"""A sentence claim shows what it rests on: spines from the sentence to its supports.

A real mounted Django server and the real reader. The paper's conclusion
sentence (contract 1.6.0: its graph names the claims it rests on) is hovered,
or tapped on a phone: a line runs from it to each supporting value or figure
on view, each support glows in its own state's colour, a failed support's line
is red and the tooltip names it, and a support on a page out of view is a
"p. N" marker at the edge of the paper that jumps there.
"""

from __future__ import annotations

import hashlib
import json

from .test_evidence_pages import evidence_host, with_files  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import TWELVE_PAGES, _reader, _shot

#: Page 1 of the twelve-page paper: a conclusion sentence and two of its
#: supports; a third support is on page 6, out of view.
ANCHORS = {
    "conclusion": {"page": 1, "bbox": [72, 520, 520, 540]},
    "auc": {"page": 1, "bbox": [72, 690, 200, 730]},
    "fig2": {"page": 1, "bbox": [320, 400, 470, 440]},
    "far": {"page": 6, "bbox": [72, 600, 200, 630]},
}
STATES = {"auc": "supported", "fig2": "not_supported", "far": "supported"}


def _sentence_paper(host, extra_supports=0):
    root = host.roots["alice"]
    (root / "manuscript.pdf").write_bytes(TWELVE_PAGES.read_bytes())
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    base = claims["claims"][0]
    anchors = dict(ANCHORS)
    states = dict(STATES)
    for i in range(extra_supports):  # many supports, spread over page 1
        cid = f"v{i}"
        anchors[cid] = {
            "page": 1,
            "bbox": [
                72 + 22 * (i % 20),
                100 + 12 * (i // 20),
                90 + 22 * (i % 20),
                110 + 12 * (i // 20),
            ],
        }
        states[cid] = "supported"
    claims["claims"] = [
        dict(
            base,
            claim_id=cid,
            claim_type="text" if cid == "conclusion" else "value",
            claim_value="We conclude it." if cid == "conclusion" else "0.5",
            status="verified",
        )
        for cid in anchors
    ]
    registry.write_text(json.dumps(claims))
    (root / "pdf-anchors.json").write_text(
        json.dumps(
            {
                "pdf_sha256": hashlib.sha256(TWELVE_PAGES.read_bytes()).hexdigest(),
                "anchors": anchors,
            }
        )
    )
    nodes = [
        {"id": "c", "kind": "claim", "label": "conclusion", "state": "not_supported"}
    ]
    edges = []
    for i, (cid, state) in enumerate(states.items()):
        nodes.append({"id": f"s{i}", "kind": "claim", "label": cid, "state": state})
        edges.append({"source": f"s{i}", "target": "c", "kind": "supports"})
    report = host.reports["alice"]
    report["schema_version"] = "1.6.0"
    report["claims"] = [
        {
            "claim_id": "conclusion",
            "location": {"file": "paper.tex", "line": 3},
            "state": "not_supported",
            "reason": "a support fails: fig2",
            "graph": {"nodes": nodes, "edges": edges},
        }
    ]
    with_files(host, "fig2")
    return root


def _sentence(page):
    overlay = page.locator('.lp-rich-overlay[data-overlay-id="conclusion"]').first
    overlay.wait_for()
    page.wait_for_function("() => window.__lpSupportsReady === true")
    return overlay


SPINES = """() => {
  const lines = [...document.querySelectorAll('.lp-support-spines line:not(.lp-support-away)')];
  const away = [...document.querySelectorAll('.lp-support-spines line.lp-support-away')].map((l) => l.dataset.support);
  const lit = [...document.querySelectorAll('.lp-rich-overlay.lp-support-lit')];
  const chips = [...document.querySelectorAll('.lp-support-chip')];
  const tip = document.querySelector('.lp-support-tip');
  return {
    lines: lines.map((l) => ({ to: l.dataset.support, state: l.dataset.state,
      stroke: getComputedStyle(l).stroke })),
    lit: lit.map((o) => [o.dataset.overlayId, o.dataset.supportState]).sort(),
    chips: chips.map((c) => c.textContent.trim()),
    tip: tip && tip.textContent,
    away,
  };
}"""


def test_hovering_a_sentence_draws_a_spine_to_each_support_on_view(
    evidence_host, mounted_browser
):
    # Arrange
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        sentence = _sentence(page)
        # Act
        sentence.hover()
        page.wait_for_timeout(400)
        drawn = page.evaluate(SPINES)
        _shot(page, "supports-hover-desktop")
        errors = page.lp_errors
    # Assert: two spines (auc, fig2 on page 1), both supports lit by state.
    assert (sorted(line["to"] for line in drawn["lines"]), drawn["lit"], errors) == (
        ["auc", "fig2"],
        [["auc", "supported"], ["fig2", "not_supported"]],
        [],
    )


def test_a_failed_support_is_drawn_red_and_named(evidence_host, mounted_browser):
    # Arrange
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        sentence = _sentence(page)
        # Act
        sentence.hover()
        page.wait_for_timeout(400)
        drawn = page.evaluate(SPINES)
        outlines = page.evaluate(
            """() => Object.fromEntries(['auc', 'fig2'].map((id) => [id,
              getComputedStyle(document.querySelector(`.lp-rich-overlay[data-overlay-id="${id}"]`)).outlineColor]))"""
        )
    # Assert: fig2's spine and its glow share one colour (the failed mark's),
    # unlike the supported auc's, and the tip names fig2.
    fig2 = next(line for line in drawn["lines"] if line["to"] == "fig2")
    assert (
        fig2["state"],
        fig2["stroke"] == outlines["fig2"],
        outlines["fig2"] != outlines["auc"],
        "fig2" in (drawn["tip"] or ""),
    ) == ("not_supported", True, True, True)


def test_a_support_on_a_page_out_of_view_is_a_marker_that_jumps_there(
    evidence_host, mounted_browser
):
    # Arrange
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        sentence = _sentence(page)
        sentence.hover()
        page.wait_for_timeout(400)
        drawn = page.evaluate(SPINES)
        # Act
        page.locator(".lp-support-chip", has_text="p. 6").first.click()
        page.wait_for_timeout(1_200)
        visible = page.evaluate("""() => { const pane = document.querySelector('.lp-reader-document').getBoundingClientRect();
          const slot = document.querySelectorAll('.lp-pdf-page-slot')[5].getBoundingClientRect();
          return slot.top < pane.bottom && slot.bottom > pane.top; }""")
    # Assert
    assert (drawn["chips"], drawn["away"], visible) == (["p. 6"], ["far"], True)


def test_on_a_phone_a_tap_keeps_the_spines(evidence_host, mounted_browser):
    # Arrange
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, 390, 664, is_mobile=True, has_touch=True) as page:
        sentence = _sentence(page)
        # Act
        sentence.tap()
        page.wait_for_timeout(600)
        drawn = page.evaluate(SPINES)
        _shot(page, "supports-tap-phone")
    # Assert
    assert sorted(line["to"] for line in drawn["lines"]) == ["auc", "fig2"]


def test_many_supports_draw_without_moving_the_page(evidence_host, mounted_browser):
    # Arrange: twenty more supports on page 1.
    _sentence_paper(evidence_host, extra_supports=20)
    with _reader(mounted_browser, 1_440, 900) as page:
        sentence = _sentence(page)
        before = page.evaluate("""() => [document.scrollingElement.scrollHeight,
          document.querySelector('.lp-reader-document').scrollHeight,
          document.querySelector('.lp-reader-document').getBoundingClientRect().top]""")
        # Act
        sentence.hover()
        page.wait_for_timeout(500)
        drawn = page.evaluate(SPINES)
        after = page.evaluate("""() => [document.scrollingElement.scrollHeight,
          document.querySelector('.lp-reader-document').scrollHeight,
          document.querySelector('.lp-reader-document').getBoundingClientRect().top]""")
        _shot(page, "supports-many-desktop")
    # Assert: 22 spines on page 1, and nothing moved.
    assert (len(drawn["lines"]), after == before) == (22, True)


def test_the_path_shows_each_support_once_with_its_own_state(evidence_host, mounted_browser):
    # Arrange: the sentence fails because of fig2; auc and far hold.
    _sentence_paper(evidence_host)
    with _reader(mounted_browser, 1_440, 900) as page:
        # Act
        _sentence(page).click()
        page.locator(".lp-claim-dag .lp-chain-row").nth(3).wait_for()
        rows = page.evaluate(
            """() => [...document.querySelectorAll('.lp-claim-dag .lp-chain-row')].map(
              (row) => [row.querySelector('.lp-chain-name').textContent, row.dataset.state])"""
        )
        _shot(page, "supports-path")
    # Assert
    assert rows == [
        ["conclusion", "failed"],
        ["auc", "verified"],
        ["far", "verified"],
        ["fig2", "failed"],
    ]
