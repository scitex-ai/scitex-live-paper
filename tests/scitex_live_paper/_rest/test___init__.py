"""The Live Paper Web API declaration: contract, entry point, read-only scopes."""

from __future__ import annotations

import tomllib
from pathlib import Path

from scitex_live_paper._rest import OPERATIONS, PLUGIN

ROOT = Path(__file__).resolve().parents[3]


def test_the_plugin_meets_the_api_contract():
    # Arrange
    from scitex_sdk.testing.api_contract import assert_contract

    # Act
    try:
        assert_contract(PLUGIN, target="scitex_live_paper._rest:PLUGIN")
        violations = ""
    except AssertionError as exc:
        violations = str(exc)
    # Assert
    assert violations == ""


def test_the_entry_point_publishes_the_plugin():
    # Arrange
    groups = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"][
        "entry-points"
    ]
    # Act
    target = groups["scitex.apis"]["live-paper"]
    # Assert
    assert target == "scitex_live_paper._rest:PLUGIN"


def test_every_operation_only_reads():
    # Arrange
    ops = OPERATIONS
    # Act
    accesses = {op.access for op in ops}
    # Assert
    assert accesses == {"read"}
