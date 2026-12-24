"""Contract 1.6.0: a claim's graph carries the claims it rests on, each with its state."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from scitex_live_paper.evidence._contract import (
    REPORT_SCHEMA_VERSION,
    ContractError,
    schema_path,
    validate_report,
)


def _report():
    return {
        "schema": "scitex-live-paper.evidence-report",
        "schema_version": "1.6.0",
        "provider": {"name": "scitex-clew", "version": "0.56.0"},
        "claims": [
            {
                "claim_id": "conclusion",
                "location": {"file": "paper.tex", "line": 9},
                "state": "not_supported",
                "reason": "a support fails: fig2",
                "graph": {
                    "nodes": [
                        {
                            "id": "c",
                            "kind": "claim",
                            "label": "conclusion",
                            "state": "not_supported",
                        },
                        {
                            "id": "s1",
                            "kind": "claim",
                            "label": "auc",
                            "state": "supported",
                        },
                        {
                            "id": "s2",
                            "kind": "claim",
                            "label": "fig2",
                            "state": "not_supported",
                        },
                    ],
                    "edges": [
                        {"source": "s1", "target": "c", "kind": "supports"},
                        {"source": "s2", "target": "c", "kind": "supports"},
                    ],
                },
            }
        ],
    }


def test_this_release_implements_contract_1_7_0():
    # Arrange
    vendored = json.loads(Path(schema_path()).read_text())
    # Act
    pair = (REPORT_SCHEMA_VERSION, vendored["$id"].rsplit("/", 1)[-1])
    # Assert
    assert pair == ("1.7.0", "1.7.0")


def test_a_report_whose_claim_rests_on_others_is_accepted():
    # Arrange
    report = _report()
    # Act
    accepted = validate_report(copy.deepcopy(report))
    # Assert
    assert accepted["claims"][0]["graph"]["nodes"][2]["state"] == "not_supported"


def test_a_node_state_outside_the_vocabulary_is_refused():
    # Arrange
    report = _report()
    report["claims"][0]["graph"]["nodes"][1]["state"] = "kinda"
    # Act
    refused = pytest.raises(ContractError, match="unknown state 'kinda'")
    # Assert
    with refused:
        validate_report(report)
