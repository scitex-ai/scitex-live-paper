"""``api/claims`` carries host file links only when the host supplies them.

Real mounted requests through the shared evidence host (no mocks): the
host's ``live_paper_evidence_links`` callable is set per request by its
resolver, exactly as the hub's mount does.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture

SOURCE = "scripts/03_analyze.py"
MANUSCRIPT = "main.tex"


def _host_links(path):
    return {"file": "/alice/demo/blob/" + path.as_posix(), "folder": "/alice/demo/"}


def _claim(response, claim_id="claim_a1b2c3d4e5f6"):
    claims = response.json()["claims"]
    return next(claim for claim in claims if claim["claim_id"] == claim_id)


def _with_files(host):
    root = host.roots["alice"]
    (root / "scripts").mkdir(exist_ok=True)
    (root / SOURCE).write_text("print('analysis')\n")
    (root / MANUSCRIPT).write_text("\\section{Results}\n")
    return root


def test_claims_link_source_and_location_when_host_links_files(evidence_host):
    # Arrange
    _with_files(evidence_host)
    evidence_host.navigation["alice"] = _host_links
    # Act
    claim = _claim(get(evidence_host, "api/claims"))
    # Assert
    assert claim["links"] == {
        "source_file": {"file": "/alice/demo/blob/" + SOURCE, "folder": "/alice/demo/"},
        "file_path": {
            "file": "/alice/demo/blob/" + MANUSCRIPT,
            "folder": "/alice/demo/",
        },
    }


def test_claims_omit_links_without_a_host_link_function(evidence_host):
    # Arrange
    _with_files(evidence_host)
    # Act
    claim = _claim(get(evidence_host, "api/claims"))
    # Assert
    assert "links" not in claim


def test_claims_omit_links_for_files_missing_from_the_project(evidence_host):
    # Arrange
    evidence_host.navigation["alice"] = _host_links
    # Act
    claim = _claim(get(evidence_host, "api/claims"))
    # Assert
    assert "links" not in claim


def test_claims_never_link_a_symlink_out_of_the_project(evidence_host):
    # Arrange
    root = _with_files(evidence_host)
    (root / SOURCE).unlink()
    (root / SOURCE).symlink_to(evidence_host.roots["bob"] / "paper.tex")
    evidence_host.navigation["alice"] = _host_links
    # Act
    claim = _claim(get(evidence_host, "api/claims"))
    # Assert
    assert "source_file" not in claim["links"]


def test_claims_without_a_source_file_carry_no_source_link(evidence_host):
    # Arrange
    _with_files(evidence_host)
    evidence_host.navigation["alice"] = _host_links
    # Act
    claim = _claim(get(evidence_host, "api/claims"), "claim_999888777666")
    # Assert
    assert "source_file" not in claim["links"]


def test_dashboard_claims_carry_the_same_links(evidence_host):
    # Arrange
    _with_files(evidence_host)
    evidence_host.navigation["alice"] = _host_links
    # Act
    dashboard = get(evidence_host, "api/dashboard").json()
    claims = {c["claim_id"]: c.get("links") for c in dashboard["claims"]["claims"]}
    # Assert
    assert (
        claims["claim_a1b2c3d4e5f6"]["source_file"]["file"]
        == "/alice/demo/blob/" + SOURCE
    )
