"""The page actions of the Live Paper Web API: downloads, evidence, citations,
comments and the Key, on a real bundle in a temp project.

The host capabilities (signed download links, the storage gate) are real
host providers registered through Django settings, exactly as a host does.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
from django.test import RequestFactory, override_settings
from scitex_live_paper._rest import OPERATIONS
from scitex_live_paper._rest._handlers import (
    create_comment,
    download_paper,
    get_claim,
    get_comment,
    list_citations,
    list_claims,
    list_comments,
    list_papers,
)
from scitex_sdk.app.api_exec import ApiCall, ApiCaller, ApiProblem
from scitex_sdk.host import AccessError, DownloadLink, ProjectAccess, StorageRefused

ROOT = Path(__file__).resolve().parents[3]
BUNDLE_MIN = ROOT / "tests" / "scitex_live_paper" / "fixtures" / "bundle-min"
OPS = {op.operation_id: op for op in OPERATIONS}
CLAIM = "claim_a1b2c3d4e5f6"

sys.path.insert(0, str(ROOT / "tests" / "scitex_live_paper" / "evidence"))
from _reference_provider import ref_project, ref_report  # noqa: F401


class Links:
    """A host signer recording what it signed."""

    def __init__(self):
        self.asked = []

    def download_link(self, project_id, paths, request, *, filename=None):
        self.asked.append((project_id, paths, filename))
        return DownloadLink("/signed/x", "2026-12-07T00:15:00Z")


class Gate:
    def __init__(self, refuse=False):
        self.refuse, self.asked = refuse, []

    def budget(self, project_id, request):  # pragma: no cover - unused here
        return None

    def require_storage_write(self, project_id, request, *, incoming_sizes):
        self.asked.append(list(incoming_sizes))
        if self.refuse:
            raise StorageRefused("Storage quota exceeded", 413, code="quota")


class User:
    def __init__(self, name):
        self.name = name

    def get_username(self):
        return self.name


def _raised(call):
    """The exception ``call`` raises, or ``None``."""
    try:
        call()
    except Exception as exc:  # noqa: BLE001 - the tests inspect it
        return exc
    return None


def _call(oid, root, *, params=None, item=None, limit=50, can_write=False):
    return ApiCall(
        operation=OPS[oid],
        caller=ApiCaller(user=User("reader-1")),
        params=params or {},
        id=item,
        project=ProjectAccess(
            id="o/p", name="my paper", root=root, can_write=can_write
        ),
        request=RequestFactory().get("/"),
        offset=0,
        limit=limit,
    )


@pytest.fixture()
def project(tmp_path):
    shutil.copytree(BUNDLE_MIN, tmp_path / "data" / "live_paper" / "bundle")
    return tmp_path


def _bundle(project):
    return project / "data" / "live_paper" / "bundle"


# ----------------------------------------------------------------- downloads


def test_download_pdf_is_a_signed_link_to_the_compiled_pdf(project):
    # Arrange
    links = Links()
    call = _call("live-paper.papers.download", project, params={"format": "pdf"})
    # Act
    with override_settings(SCITEX_DOWNLOAD_LINKS=links):
        data = download_paper(call)
    # Assert
    assert (data["download_url"], data["content_type"], links.asked) == (
        "/signed/x",
        "application/pdf",
        [("o/p", "data/live_paper/bundle/manuscript.pdf", None)],
    )


def test_download_reports_size_and_sha256_of_the_file(project):
    # Arrange
    import hashlib

    pdf = _bundle(project) / "manuscript.pdf"
    call = _call("live-paper.papers.download", project)
    # Act
    with override_settings(SCITEX_DOWNLOAD_LINKS=Links()):
        data = download_paper(call)
    # Assert
    assert (data["format"], data["size_bytes"], data["sha256"]) == (
        "pdf",
        pdf.stat().st_size,
        hashlib.sha256(pdf.read_bytes()).hexdigest(),
    )


def test_download_claims_links_claims_json(project):
    # Arrange
    links = Links()
    call = _call("live-paper.papers.download", project, params={"format": "claims"})
    # Act
    with override_settings(SCITEX_DOWNLOAD_LINKS=links):
        data = download_paper(call)
    # Assert
    assert (data["filename"], links.asked[0][1]) == (
        "claims.json",
        "data/live_paper/bundle/claims.json",
    )


def test_download_bundle_is_one_named_zip_of_the_bundle_files(project):
    # Arrange
    links = Links()
    call = _call("live-paper.papers.download", project, params={"format": "bundle"})
    # Act
    with override_settings(SCITEX_DOWNLOAD_LINKS=links):
        data = download_paper(call)
    _pid, paths, filename = links.asked[0]
    # Assert
    assert (
        filename,
        data["content_type"],
        "data/live_paper/bundle/claims.json" in paths,
    ) == (
        "my-paper-live-paper.zip",
        "application/zip",
        True,
    )


def test_download_of_a_missing_format_is_a_404_problem(project):
    # Arrange
    call = _call("live-paper.papers.download", project, params={"format": "tex"})
    # Act
    with override_settings(SCITEX_DOWNLOAD_LINKS=Links()):
        run = lambda: download_paper(call)
        # Assert
        with pytest.raises(ApiProblem, match="no manuscript.tex"):
            run()


def test_download_never_signs_a_linked_figure(project, tmp_path_factory):
    # Arrange
    outside = tmp_path_factory.mktemp("outside") / "secret.png"
    outside.write_bytes(b"x")
    (_bundle(project) / "figz" / "leak.png").symlink_to(outside)
    links = Links()
    call = _call("live-paper.papers.download", project, params={"format": "bundle"})
    # Act
    with override_settings(SCITEX_DOWNLOAD_LINKS=links):
        outcome = _raised(lambda: download_paper(call))
    # Assert
    assert (getattr(outcome, "status", None), links.asked) == (403, [])


def test_download_without_a_host_signer_is_unavailable(project):
    # Arrange
    from scitex_sdk.host import CapabilityUnavailable

    call = _call("live-paper.papers.download", project)
    # Act
    with override_settings(SCITEX_DOWNLOAD_LINKS=None):
        run = lambda: download_paper(call)
        # Assert
        with pytest.raises(CapabilityUnavailable):
            run()


def test_papers_list_names_the_formats_it_can_download(project):
    # Arrange
    call = _call("live-paper.papers.list", project)
    # Act
    row = list_papers(call).items[0]
    # Assert
    assert row["formats"] == ["pdf", "claims", "bundle"]


def test_papers_list_carries_the_bundles_legend(project):
    # Arrange
    claims = _bundle(project) / "claims.json"
    raw = json.loads(claims.read_text())
    raw = raw if isinstance(raw, dict) else {"claims": raw}
    raw["legend"] = {"statuses": [{"status": "verified", "label": "Matches"}]}
    claims.write_text(json.dumps(raw))
    call = _call("live-paper.papers.list", project)
    # Act
    legend = list_papers(call).items[0]["legend"]
    # Assert
    assert legend["statuses"][0]["label"] == "Matches"


# ------------------------------------------------------------------ evidence


def test_claims_list_filters_by_type(project):
    # Arrange
    call = _call("live-paper.claims.list", project, params={"type": "nope"})
    # Act
    page = list_claims(call)
    # Assert
    assert page.total == 0


def test_claims_get_without_an_evidence_report_has_no_trace(project):
    # Arrange
    call = _call("live-paper.claims.get", project, item=CLAIM)
    # Act
    claim = get_claim(call)
    # Assert
    assert claim["evidence"] is None


def test_claims_get_carries_the_evidence_trace(project, ref_report):
    # Arrange
    report = json.loads(json.dumps(ref_report))
    report["claims"][0]["claim_id"] = CLAIM
    (_bundle(project) / "evidence-report.json").write_text(json.dumps(report))
    call = _call("live-paper.claims.get", project, item=CLAIM)
    # Act
    evidence = get_claim(call)["evidence"]
    # Assert
    assert (evidence["claim_id"], {"state", "reason", "graph"} <= set(evidence)) == (
        CLAIM,
        True,
    )


# ----------------------------------------------------------------- citations


def test_citations_list_is_empty_without_a_verification_report(project):
    # Arrange
    call = _call("live-paper.citations.list", project)
    # Act
    page = list_citations(call)
    # Assert
    assert (page.items, page.total) == ([], 0)


def test_citations_list_lists_the_citation_claims_by_status(project):
    # Arrange
    claims = _bundle(project) / "claims.json"
    raw = json.loads(claims.read_text())
    raw = raw if isinstance(raw, dict) else {"claims": raw}
    raw["citations"] = [
        {"claim_type": "citation", "cite_key": "smith2020", "status": "verified"},
        {"claim_type": "citation", "cite_key": "doe2021", "status": "failed"},
    ]
    claims.write_text(json.dumps(raw))
    call = _call("live-paper.citations.list", project, params={"status": "failed"})
    # Act
    keys = [row["key"] for row in list_citations(call).items]
    # Assert
    assert keys == ["doe2021"]


# ------------------------------------------------------------------ comments


def _comment(project, body="Check this value", target=None, gate=None):
    call = _call(
        "live-paper.comments.create",
        project,
        params={"body": body, "target": target or {"claim_id": CLAIM}},
        can_write=True,
    )
    with override_settings(SCITEX_STORAGE_GATE=gate or Gate()):
        return create_comment(call)


def test_a_created_comment_is_listed_with_the_caller_as_author(project):
    # Arrange
    created = _comment(project)
    call = _call("live-paper.comments.list", project, params={"claim_id": CLAIM})
    # Act
    rows = list_comments(call).items
    # Assert
    assert [(r["id"], r["author"]) for r in rows] == [(created["id"], "reader-1")]


def test_a_comment_is_read_back_by_its_id(project):
    # Arrange
    created = _comment(project, target={"page": 2})
    call = _call("live-paper.comments.get", project, item=created["id"])
    # Act
    comment = get_comment(call)
    # Assert
    assert comment["target"] == {"page": 2}


def test_comments_list_filters_by_page(project):
    # Arrange
    _comment(project, target={"page": 2})
    _comment(project, target={"quote": "a passage"})
    call = _call("live-paper.comments.list", project, params={"page": 2})
    # Act
    page = list_comments(call)
    # Assert
    assert page.total == 1


def test_a_comment_without_one_anchor_is_a_400_problem(project):
    # Arrange
    target = {"page": 1, "quote": "both"}
    # Act
    run = lambda: _comment(project, target=target)
    # Assert
    with pytest.raises(ApiProblem, match="exactly one anchor"):
        run()


def test_a_comment_refused_by_the_storage_gate_writes_nothing(project):
    # Arrange
    gate = Gate(refuse=True)
    # Act
    outcome = _raised(lambda: _comment(project, gate=gate))
    # Assert
    assert (
        isinstance(outcome, StorageRefused),
        (_bundle(project) / "live-paper-comments.json").exists(),
    ) == (True, False)


def test_a_comment_needs_project_write_access(project):
    # Arrange
    call = _call(
        "live-paper.comments.create",
        project,
        params={"body": "x", "target": {"page": 1}},
        can_write=False,
    )
    # Act
    with override_settings(SCITEX_STORAGE_GATE=Gate()):
        run = lambda: create_comment(call)
        # Assert
        with pytest.raises(AccessError):
            run()


def test_a_linked_comment_sidecar_is_refused(project, tmp_path_factory):
    # Arrange
    outside = tmp_path_factory.mktemp("outside") / "c.json"
    outside.write_text("{}")
    (_bundle(project) / "live-paper-comments.json").symlink_to(outside)
    call = _call("live-paper.comments.list", project)
    # Act
    run = lambda: list_comments(call)
    # Assert
    with pytest.raises(ApiProblem, match="link or outside"):
        run()


def test_an_unknown_comment_is_a_404_problem(project):
    # Arrange
    call = _call("live-paper.comments.get", project, item="c_nope")
    # Act
    run = lambda: get_comment(call)
    # Assert
    with pytest.raises(ApiProblem, match="No such comment"):
        run()
