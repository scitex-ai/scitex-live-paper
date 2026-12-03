"""Run claim-order.js (claim states, navigation, deep links) with Node."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
MODULE = (
    Path(__file__).resolve().parents[2]
    / "src/scitex_live_paper/_django/static/live_paper/js/claim-order.js"
)
SCRIPT = """
import fs from 'node:fs';
const source = fs.readFileSync(process.argv[1], 'utf8');
const order = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
const [name, args] = JSON.parse(process.argv[2]);
let result;
if (name === 'listOrder') result = order.listOrder(args[0], order.evidenceIndex(args[1])).map((c) => c.claim_id);
else result = order[name](...args);
process.stdout.write(JSON.stringify(result));
"""

#: Reading order: page 1 top (y1=700) then lower (y1=300), then page 2, then
#: the unanchored claim in registry order.
CLAIMS = [
    {"claim_id": "p2", "extras": {"anchor": {"page": 2, "bbox": [50, 600, 90, 620]}}},
    {
        "claim_id": "p1-low",
        "extras": {"anchor": {"page": 1, "bbox": [50, 280, 90, 300]}},
    },
    {"claim_id": "free"},
    {"claim_id": "p1-top", "anchor": {"page": 1, "bbox": [50, 680, 90, 700]}},
]
PACKET = {
    "needs_inspection": [
        {"claim_id": "p2", "state": "not_supported"},
        {"claim_id": "free", "state": "no_evidence_graph"},
    ],
    "supported": [{"claim_id": "p1-low", "state": "supported"}],
}


def run(name, *args):
    command = [
        NODE,
        "--input-type=module",
        "-e",
        SCRIPT,
        str(MODULE),
        json.dumps([name, args]),
    ]
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=10, check=True
    )
    return json.loads(completed.stdout)


pytestmark = pytest.mark.skipif(
    NODE is None, reason="Node.js is needed to execute the real module"
)


def test_reading_order_follows_the_pdf_page_then_top_to_bottom():
    # Arrange
    # Act
    order = run("readingOrder", CLAIMS)
    # Assert
    assert order == ["p1-top", "p1-low", "p2", "free"]


def test_claims_list_shows_needing_inspection_first_then_supported_then_unassessed():
    # Arrange
    # Act
    order = run("listOrder", CLAIMS, PACKET)
    # Assert
    assert order == ["p2", "free", "p1-low", "p1-top"]


def test_previous_and_next_step_through_reading_order_and_stop_at_the_ends():
    # Arrange
    reading = ["a", "b", "c"]
    # Act
    steps = [
        run("step", reading, "b", -1),
        run("step", reading, "b", 1),
        run("step", reading, "c", 1),
    ]
    # Assert
    assert steps == ["a", "c", None]


def test_next_needing_inspection_wraps_and_is_none_when_it_is_the_only_one():
    # Arrange
    inspection = ["x", "y"]
    # Act
    found = [
        run("nextInspection", inspection, "y"),
        run("nextInspection", inspection, "a"),
        run("nextInspection", ["x"], "x"),
    ]
    # Assert
    assert found == ["x", "x", None]


def test_position_text_names_reading_and_inspection_positions():
    # Arrange
    # Act
    text = run("positionText", ["a", "b", "c"], ["c"], "c")
    # Assert
    assert text == "Claim 3 of 3 in reading order · 1 of 1 needing inspection"


def test_deep_link_fragment_round_trips_an_id_with_reserved_characters():
    # Arrange
    claim_id = "fig 1/acc#2"
    # Act
    found = run("claimIdFromHash", run("claimHash", claim_id), [claim_id])
    # Assert
    assert found == claim_id


def test_deep_link_to_an_unknown_claim_opens_nothing():
    # Arrange
    # Act
    found = [
        run("claimIdFromHash", "#claim-missing", ["a"]),
        run("claimIdFromHash", "#top", ["a"]),
    ]
    # Assert
    assert found == [None, None]


def test_claim_values_read_as_stated_like_the_server_renderer():
    # Arrange
    from scitex_live_paper._renderer._values import display_value

    cases = [
        ({"value": 5_000}, None),
        ({"n": 51, "N": 51}, None),
        ({"chi2": 3.2, "p": 0.07}, "chi2 = 3.2, p = 0.07"),
        ({"a": 1, "b": 2}, None),
        ([1, 2], None),
        ({}, None),
    ]
    # Act
    shown = [run("displayValue", value, stated) for value, stated in cases]
    # Assert
    assert shown == [display_value(value, stated) for value, stated in cases]


def test_claims_list_state_is_short_with_its_symbol():
    # Arrange
    entries = [
        {"state": "supported", "symbol": "✓", "label": "Supported by evidence"},
        {"state": "no_evidence_graph", "symbol": "∅", "label": "No evidence graph"},
        {"state": "future_state", "label": "Something new"},
    ]
    # Act
    labels = [run("shortStateLabel", entry) for entry in entries]
    # Assert
    assert labels == ["✓ Supported", "∅ No graph", "Something new"]


def test_figure_claim_reads_as_label_and_caption_title_not_raw_latex():
    # Arrange
    claims = [
        {
            "claim_value": "\\ref{fig:overview}",
            "figure": {
                "label": "fig:overview",
                "caption": "Two classifiers. A, Test images.",
            },
        },
        {"claim_value": "\\ref{fig:bare}", "figure": {"label": "fig:bare"}},
        {"claim_value": "0.97"},
        {},
    ]
    # Act
    names = [run("claimText", claim) for claim in claims]
    # Assert
    assert names == ["fig:overview — Two classifiers.", "fig:bare", "0.97", None]


def test_numbered_figure_claim_reads_as_figure_n_and_caption_title():
    # Arrange
    claims = [
        {
            "claim_value": "\\ref{fig:overview}",
            "figure": {
                "label": "fig:overview",
                "caption": "Two classifiers. A, Test images.",
                "number": 2,
            },
        },
        {"figure": {"label": "fig:bare", "number": 1}},
    ]
    # Act
    names = [run("claimText", claim) for claim in claims]
    figures = [run("figureName", claim["figure"]) for claim in claims]
    # Assert
    assert (names, figures) == (
        ["Figure 2 — Two classifiers.", "Figure 1"],
        ["Figure 2", "Figure 1"],
    )
