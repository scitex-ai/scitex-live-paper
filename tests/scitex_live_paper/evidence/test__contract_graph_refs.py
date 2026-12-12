"""Contract 1.5.0: provenance shared by many claims is written once.

A provider may put a graph shared by several claims in the top-level
``graphs`` map and give each claim ``{"ref": id, ...}`` with only its own
nodes and edges (its claim node and the edges into it). The reader resolves
the reference on validation, so every consumer reads the same inline graph a
1.4 report would carry. A 1.4 report is read unchanged.
"""

from __future__ import annotations

import copy
import json

import pytest
from scitex_live_paper.evidence import ContractError, schema_path, validate_report

SHARED = {
    "nodes": [
        {"id": "f1", "kind": "input", "label": "data/a.csv", "hash": "sha256:aa"},
        {"id": "p1", "kind": "process", "label": "run-1"},
        {
            "id": "f2",
            "kind": "output",
            "label": "results/out.json",
            "hash": "sha256:bb",
        },
    ],
    "edges": [
        {"source": "f1", "target": "p1", "kind": "input"},
        {"source": "p1", "target": "f2", "kind": "output"},
    ],
}


def _own(claim_id, **extra):
    return {
        "ref": "g0123456789abcdef",
        "nodes": [{"id": "c", "kind": "claim", "label": claim_id}],
        "edges": [{"source": "f2", "target": "c", "kind": "supports"}],
        **extra,
    }


def _report(*graphs, version="1.5.0"):
    claims = [
        {
            "claim_id": f"v{i}",
            "location": {"file": "paper.tex", "line": i + 1},
            "state": "supported",
            "reason": "Recorded value matches",
            "graph": graph,
        }
        for i, graph in enumerate(graphs)
    ]
    report = {
        "schema": "scitex-live-paper.evidence-report",
        "schema_version": version,
        "provider": {"name": "synthetic", "version": "1"},
        "claims": claims,
    }
    if version == "1.5.0":
        report["graphs"] = {"g0123456789abcdef": copy.deepcopy(SHARED)}
    return report


def _inline(claim_id):
    """The graph a 1.4 report would carry for the same claim."""
    return {
        "nodes": [*SHARED["nodes"], {"id": "c", "kind": "claim", "label": claim_id}],
        "edges": [
            *SHARED["edges"],
            {"source": "f2", "target": "c", "kind": "supports"},
        ],
        "summary": "level-1 pruned graph",
    }


def test_each_claim_resolves_to_the_graph_a_1_4_report_carries():
    # Arrange
    report = _report(
        _own("v0", summary="level-1 pruned graph"),
        _own("v1", summary="level-1 pruned graph"),
    )

    # Act
    validated = validate_report(report)

    # Assert
    assert ([c["graph"] for c in validated["claims"]], "graphs" in validated) == (
        [_inline("v0"), _inline("v1")],
        False,
    )


def test_a_claims_own_node_replaces_the_shared_one_and_edges_are_not_repeated():
    # Arrange: this claim's output carries a failure; an edge is given twice.
    failed = {
        **SHARED["nodes"][2],
        "failure": {"kind": "mismatched", "detail": "20 vs 21"},
    }
    own = _own("v0")
    own["nodes"].append(failed)
    own["edges"].append(SHARED["edges"][0])
    report = _report(own)

    # Act
    graph = validate_report(report)["claims"][0]["graph"]

    # Assert
    assert (
        [n["id"] for n in graph["nodes"]],
        graph["nodes"][2],
        len(graph["edges"]),
    ) == (
        ["f1", "p1", "f2", "c"],
        failed,
        3,
    )


def test_an_unknown_ref_is_a_contract_error():
    # Arrange
    report = _report(_own("v0"))
    report["claims"][0]["graph"]["ref"] = "gmissing"

    # Act
    try:
        validate_report(report)
        message = None
    except ContractError as error:
        message = str(error)

    # Assert
    assert message is not None and "names no entry of graphs" in message


def test_a_1_4_report_is_read_unchanged():
    # Arrange
    report = _report(_inline("v0"), version="1.4.0")
    before = copy.deepcopy(report)

    # Act
    validated = validate_report(report)

    # Assert
    assert validated == before


def test_the_shipped_json_schema_accepts_a_1_5_report():
    # Arrange
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(schema_path().read_text())
    report = _report(_own("v0"), _own("v1"))

    # Act
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(report))

    # Assert
    assert errors == []
