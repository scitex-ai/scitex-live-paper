"""The evidence report is parsed once per version, and the packet stays small.

A provider that pre-draws its graphs writes a few hundred kB of SVG per
claim, so a real paper's report runs to tens of MB. The viewer asks for the
report on every page, claim and graph request; the parse is reused while the
file is unchanged and redone as soon as it is rewritten. The review packet
served as ``review.json`` leaves the drawings out (each claim's drawing is
served on its own), so a page load does not download every drawing.
"""

from __future__ import annotations

import copy
import json
import os

from scitex_live_paper._django._evidence_files import ResourceError
from scitex_live_paper._django._evidence_request import read_report
from scitex_live_paper.evidence import without_drawings


def _write(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_an_unchanged_report_is_parsed_once(tmp_path):
    # Arrange
    _write(tmp_path / "evidence-report.json", {"claims": [{"claim_id": "a"}]})

    # Act
    first = read_report(tmp_path, 1_000)
    second = read_report(tmp_path, 1_000)

    # Assert
    assert (second is first, first["claims"][0]["claim_id"]) == (True, "a")


def test_a_rewritten_report_is_read_again(tmp_path):
    # Arrange
    report = tmp_path / "evidence-report.json"
    _write(report, {"claims": [{"claim_id": "a"}]})
    read_report(tmp_path, 1_000)
    _write(report, {"claims": [{"claim_id": "b"}, {"claim_id": "c"}]})
    stamp = os.stat(report).st_mtime_ns + 1_000_000
    os.utime(report, ns=(stamp, stamp))

    # Act
    again = read_report(tmp_path, 1_000)

    # Assert
    assert [claim["claim_id"] for claim in again["claims"]] == ["b", "c"]


def test_the_size_limit_holds_for_a_report_already_parsed(tmp_path):
    # Arrange
    _write(tmp_path / "evidence-report.json", {"claims": [{"claim_id": "a"}]})
    read_report(tmp_path, 1_000)

    # Act
    try:
        read_report(tmp_path, 8)
        status = None
    except ResourceError as refused:
        status = refused.status

    # Assert
    assert status == 413


def test_review_packet_leaves_out_drawings_only():
    # Arrange
    drawing = {"media_type": "image/svg+xml", "data": "<svg/>"}
    graph = {"nodes": [{"id": "c", "kind": "claim"}], "edges": [], "rendering": drawing}
    packet = {
        "schema": "packet",
        "needs_inspection": [{"claim_id": "a", "graph": graph}],
        "supported": [{"claim_id": "b", "graph": None}],
    }
    original = copy.deepcopy(packet)

    # Act
    slim = without_drawings(packet)

    # Assert
    assert (slim, packet) == (
        {
            "schema": "packet",
            "needs_inspection": [
                {"claim_id": "a", "graph": {"nodes": graph["nodes"], "edges": []}}
            ],
            "supported": [{"claim_id": "b", "graph": None}],
        },
        original,
    )
