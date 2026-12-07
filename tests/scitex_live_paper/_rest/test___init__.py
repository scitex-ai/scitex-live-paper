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


def test_only_comment_creation_writes():
    # Arrange
    ops = OPERATIONS
    # Act
    writes = [op.operation_id for op in ops if op.access == "write"]
    # Assert
    assert writes == ["live-paper.comments.create"]


def test_the_page_actions_are_operations():
    # Arrange
    expected = {
        "live-paper.papers.list",
        "live-paper.papers.download",
        "live-paper.claims.list",
        "live-paper.claims.get",
        "live-paper.citations.list",
        "live-paper.comments.list",
        "live-paper.comments.get",
        "live-paper.comments.create",
    }
    # Act
    declared = {op.operation_id for op in OPERATIONS}
    # Assert
    assert declared == expected


def test_comment_writes_need_their_own_scope():
    # Arrange
    create = next(op for op in OPERATIONS if op.verb == "create")
    # Act
    scope = create.scope
    # Assert
    assert scope == "live-paper:comments:write"
