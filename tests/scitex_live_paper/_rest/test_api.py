"""The Live Paper Web API: contract, entry point, and handlers on a real bundle."""

from __future__ import annotations

import shutil
import tomllib
from pathlib import Path

import pytest
from scitex_live_paper._rest import OPERATIONS, PLUGIN
from scitex_live_paper._rest._handlers import get_claim, list_claims, list_papers
from scitex_sdk.app.api_exec import ApiCall, ApiCaller, ApiProblem
from scitex_sdk.host import ProjectAccess

ROOT = Path(__file__).resolve().parents[3]
BUNDLE_MIN = ROOT / "tests" / "scitex_live_paper" / "fixtures" / "bundle-min"
OPS = {op.operation_id: op for op in OPERATIONS}


def _call(oid, root, *, params=None, item=None, limit=50):
    return ApiCall(
        operation=OPS[oid],
        caller=ApiCaller(user=None),
        params=params or {},
        id=item,
        project=ProjectAccess(id="o/p", name="p", root=root),
        offset=0,
        limit=limit,
    )


@pytest.fixture()
def project(tmp_path):
    shutil.copytree(BUNDLE_MIN, tmp_path / "data" / "live_paper" / "bundle")
    return tmp_path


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


def test_papers_list_summarises_the_project_paper(project):
    # Arrange
    call = _call("live-paper.papers.list", project)
    # Act
    row = list_papers(call).items[0]
    # Assert
    assert (row["id"], row["claim_count"], row["claims_by_status"]) == (
        "data/live_paper/bundle",
        3,
        {"registered": 1, "suspect": 1, "verified": 1},
    )


def test_papers_list_is_empty_for_a_project_without_a_bundle(tmp_path):
    # Arrange
    call = _call("live-paper.papers.list", tmp_path)
    # Act
    page = list_papers(call)
    # Assert
    assert (page.items, page.total) == ([], 0)


def test_claims_list_filters_by_status(project):
    # Arrange
    call = _call("live-paper.claims.list", project, params={"status": "verified"})
    # Act
    ids = [row["id"] for row in list_claims(call).items]
    # Assert
    assert ids == ["claim_a1b2c3d4e5f6"]


def test_claims_list_pages_with_the_total(project):
    # Arrange
    call = _call("live-paper.claims.list", project, limit=2)
    # Act
    page = list_claims(call)
    # Assert
    assert (len(page.items), page.has_more, page.total) == (2, True, 3)


def test_claims_list_without_a_bundle_is_a_404_problem(tmp_path):
    # Arrange
    call = _call("live-paper.claims.list", tmp_path)
    # Act
    run = lambda: list_claims(call)
    # Assert
    with pytest.raises(ApiProblem, match="no Live Paper bundle"):
        run()


def test_claims_get_traces_the_claim_to_its_source(project):
    # Arrange
    call = _call("live-paper.claims.get", project, item="claim_a1b2c3d4e5f6")
    # Act
    claim = get_claim(call)
    # Assert
    assert {"source_file", "source_hash", "producing_script", "anchor"} <= set(claim)


def test_claims_get_of_an_unknown_claim_is_a_404_problem(project):
    # Arrange
    call = _call("live-paper.claims.get", project, item="claim_nope")
    # Act
    run = lambda: get_claim(call)
    # Assert
    with pytest.raises(ApiProblem, match="No such claim"):
        run()


def test_a_linked_bundle_member_is_refused(project, tmp_path_factory):
    # Arrange
    outside = tmp_path_factory.mktemp("outside") / "claims.json"
    member = project / "data" / "live_paper" / "bundle" / "dag.mmd"
    outside.write_text("graph TD\n")
    member.unlink()
    member.symlink_to(outside)
    call = _call("live-paper.claims.list", project)
    # Act
    run = lambda: list_claims(call)
    # Assert
    with pytest.raises(ApiProblem, match="link or outside"):
        run()
