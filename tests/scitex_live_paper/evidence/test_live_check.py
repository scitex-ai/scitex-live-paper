"""Live verification re-reads real files on disk (no mocks).

A SERI-shaped project: the paper bundle sits inside the project, carries a
copy of each cited source under ``sources/`` with the SHA-256 the claim
cites, and names the project file it was copied from (``project_source``).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest
import yaml

from scitex_live_paper import bundle as bundle_module
from scitex_live_paper.evidence import _file_state
from scitex_live_paper.evidence.live_check import LIVE_STATUS_SCHEMA
from scitex_live_paper.evidence.live_check import check_claims as _check_claims

FIXTURE_PDF = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min" / "manuscript.pdf"


def check_claims(*given, **options):
    """The check with time to read the files: on a busy machine the reader's 0.4 s are not enough."""
    return _check_claims(*given, **{"wait": 20.0, **options})


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_project(root: Path, *, cited_hash_chars: int = 64) -> tuple[Path, Path]:
    """``(project, bundle)``: two claims citing two copied CSV sources."""
    project = root / "project"
    (project / "data").mkdir(parents=True)
    (project / "data" / "gdp.csv").write_text("year,gdp\n2025,101.5\n")
    (project / "data" / "jobs.csv").write_text("month,ratio\n2026-10,1.21\n")
    bundle = project / "articles" / "2026-10" / "v1"
    (bundle / "sources").mkdir(parents=True)
    shutil.copyfile(FIXTURE_PDF, bundle / "manuscript.pdf")
    claims = []
    for claim_id, name, value in (("F01", "gdp.csv", "101.5"), ("F02", "jobs.csv", "1.21")):
        shutil.copyfile(project / "data" / name, bundle / "sources" / name)
        claims.append({
            "claim_id": claim_id,
            "file_path": "manuscript.pdf",
            "claim_type": "value",
            "claim_value": value,
            "source_file": f"sources/{name}",
            "source_hash": _sha(bundle / "sources" / name)[:cited_hash_chars],
            "project_source": f"data/{name}",
        })
    (bundle / "claims.json").write_text(json.dumps({"claims": claims}))
    # The sources the bundle ships, as a provider records them.
    (bundle / "provenance.yaml").write_text(yaml.safe_dump({"sessions": {"article": {
        "inputs": [{"path": c["source_file"], "hash": c["source_hash"]} for c in claims]}}}))
    return project, bundle


def make_recorded_project(root: Path) -> tuple[Path, Path]:
    """:func:`make_project` with both numbers verified and the provider's record of their paths."""
    project, bundle = make_project(root)
    record = json.loads((bundle / "claims.json").read_text())
    for claim in record["claims"]:
        claim["status"] = "verified"
    (bundle / "claims.json").write_text(json.dumps(record))
    write_report(project, bundle)
    return project, bundle


def write_report(project: Path, bundle: Path, **changes) -> dict:
    """The provider's record of the paper: each claim read from its project source by one script.

    ``changes`` (claim id -> fields) go over a claim's entry; ``graph`` None leaves the path out.
    """
    script = project / "scripts" / "read.py"
    script.parent.mkdir(exist_ok=True)
    script.write_text("print('read')\n")
    record = json.loads((bundle / "claims.json").read_text())["claims"]
    entries = []
    for claim in record:
        source, rests = claim.get("project_source") or claim.get("source_file"), claim.get("supports") or []
        nodes = [{"id": "c", "kind": "claim", "label": claim["claim_id"]}]
        edges = []
        if claim.get("source_file"):
            nodes += [{"id": "p", "kind": "process", "label": "read", "script": {"file": "scripts/read.py", "hash": _sha(script)}},
                      {"id": "f", "kind": "input", "label": source, "hash": claim["source_hash"]}]
            edges += [{"source": "f", "target": "p", "kind": "input"}, {"source": "p", "target": "c", "kind": None}]
        for number, name in enumerate(rests):
            nodes.append({"id": f"s{number}", "kind": "claim", "label": name, "state": "supported"})
            edges.append({"source": f"s{number}", "target": "c", "kind": "supports"})
        entries.append({
            "claim_id": claim["claim_id"], "state": "supported", "reason": "Read again.",
            "claim_type": claim.get("claim_type"), "stated_text": claim.get("claim_value"),
            "stated_value": claim.get("claim_value"),
            "location": {"file": claim["file_path"], "line": None, "label": None},
            "source": {"file": claim.get("source_file"), "locator": None},
            "graph": {"nodes": nodes, "edges": edges}, **changes.get(claim["claim_id"], {})})
    report = {"schema": "scitex-live-paper.evidence-report", "schema_version": "1.6.0",
              "provider": {"name": "test-provider", "version": "1"}, "claims": entries}
    (bundle / "evidence-report.json").write_text(json.dumps(report))
    return report


def by_id(status: dict) -> dict:
    return {claim["claim_id"]: claim for claim in status["claims"]}


@pytest.fixture
def project(tmp_path):
    return make_project(tmp_path)


def test_an_untouched_paper_is_verified_and_its_chain_intact(project):
    # Arrange
    root, bundle = project
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    # Assert
    assert (status["schema"], status["chain"], status["updates"],
            status["counts"]["verified"]) == (LIVE_STATUS_SCHEMA, "intact", 0, 2)


def test_a_changed_source_copy_breaks_the_chain(project):
    # Arrange
    root, bundle = project
    (bundle / "sources" / "gdp.csv").write_text("year,gdp\n2025,99.0\n")
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    # Assert
    assert (status["chain"], by_id(status)["F01"]["status"],
            by_id(status)["F02"]["status"]) == ("broken", "source_changed", "verified")


def test_a_vanished_source_is_not_checked_which_proves_no_change(project):
    # Arrange
    root, bundle = project
    (bundle / "sources" / "jobs.csv").unlink()
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    # Assert
    assert (status["chain"], by_id(status)["F02"]["status"], by_id(status)["F02"]["present"]["state"]) == (
        "intact", "source_missing", "not_checked")


def test_a_shipped_source_is_missing_even_without_a_project(project):
    # Arrange
    _root, bundle = project
    (bundle / "sources" / "jobs.csv").unlink()
    # Act
    status = check_claims(bundle_module.load(bundle))
    # Assert
    assert (status["chain"], by_id(status)["F02"]["status"]) == ("intact", "source_missing")


def test_an_unshipped_source_out_of_reach_is_unchecked_not_missing(project):
    # Arrange: the provenance does not list the copy and no project is given.
    _root, bundle = project
    (bundle / "provenance.yaml").unlink()
    (bundle / "sources" / "jobs.csv").unlink()
    # Act
    status = check_claims(bundle_module.load(bundle))
    # Assert
    assert (status["chain"], by_id(status)["F02"]["status"]) == ("intact", "unchecked")


def test_an_unshipped_source_out_of_reach_says_it_was_not_looked_at_again(project):
    # Arrange
    _root, bundle = project
    (bundle / "provenance.yaml").unlink()
    (bundle / "sources" / "jobs.csv").unlink()
    # Act
    status = check_claims(bundle_module.load(bundle))
    # Assert
    assert by_id(status)["F02"].get("checked") == "unavailable"


def test_a_contradicting_evidence_report_is_a_value_mismatch(project):
    # Arrange
    root, bundle = project
    report = {"claims": [{"claim_id": "F01", "state": "not_supported",
                          "reason": "The source holds 99.0 at the cited location.",
                          "stated_value": 101.5, "source": {"file": "x", "value": 99.0}}]}
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root, report=report))["F01"]
    # Assert
    assert (claim["status"], claim["stated_value"], claim["source_value"]) == (
        "value_mismatch", 101.5, 99.0)


def test_a_newer_project_source_is_offered_as_an_update_without_breaking_the_paper(project):
    # Arrange
    root, bundle = project
    (root / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    claim = by_id(status)["F01"]
    # Assert
    assert (status["chain"], status["updates"], claim["status"], claim["update"]["state"],
            claim["update"]["current_hash"]) == (
        "intact", 1, "verified", "changed", _sha(root / "data" / "gdp.csv"))


def test_a_number_from_the_papers_own_copy_says_that_the_project_has_a_newer_file(tmp_path):
    # Arrange
    root, bundle = make_recorded_project(tmp_path)
    report = json.loads((bundle / "evidence-report.json").read_text())
    (root / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
    # Act
    claims = by_id(check_claims(bundle_module.load(bundle), project_root=root, report=report, wait=20.0))
    # Assert
    assert (claims["F01"]["present"]["state"], claims["F01"]["present"]["newer"]["ja"], "newer" in claims["F02"]["present"]) == (
        "unchanged", "この数字は、論文に付けたデータのとおりです。プロジェクトの gdp.csv は、その後更新されました。", False)


def test_a_new_time_stamp_on_the_same_content_is_no_update(tmp_path):
    # Arrange
    root, bundle = make_recorded_project(tmp_path)
    (root / "data" / "gdp.csv").write_text((root / "data" / "gdp.csv").read_text())
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root, wait=20.0))["F01"]
    # Assert
    assert ("update" in claim, "newer" in claim["present"]) == (False, False)


def test_a_changed_copy_wins_over_a_newer_project_file(tmp_path):
    # Arrange: the paper's own copy no longer is the recorded one, and the project has moved on.
    root, bundle = make_recorded_project(tmp_path)
    report = json.loads((bundle / "evidence-report.json").read_text())
    (root / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
    (bundle / "sources" / "gdp.csv").write_text("year,gdp\n2025,99.0\n")
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root, report=report, wait=20.0)
    present = by_id(status)["F01"]["present"]
    # Assert
    assert (status["chain"], present["state"], present["group"], "newer" in present) == ("broken", "changed", "changed", False)


def test_without_a_copy_the_project_file_decides(tmp_path):
    # Arrange: the paper cites the project's file itself.
    root, bundle = make_recorded_project(tmp_path)
    record = json.loads((bundle / "claims.json").read_text())
    for claim in record["claims"]:
        claim["source_file"] = claim.pop("project_source")
    (bundle / "claims.json").write_text(json.dumps(record))
    report = write_report(root, bundle)
    (root / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
    # Act
    found = by_id(check_claims(bundle_module.load(bundle), project_root=root, report=report, wait=20.0))
    # Assert
    assert (found["F01"]["present"]["group"], found["F02"]["present"]["group"]) == ("changed", "verified")


def test_a_removed_project_source_is_reported_on_the_update(project):
    # Arrange
    root, bundle = project
    (root / "data" / "jobs.csv").unlink()
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root))["F02"]
    # Assert
    assert (claim["status"], claim["update"]) == ("verified", {"source": "data/jobs.csv", "state": "missing"})


def test_without_a_project_root_only_the_bundle_is_checked(project):
    # Arrange
    root, bundle = project
    (root / "data" / "gdp.csv").write_text("changed\n")
    # Act
    status = check_claims(bundle_module.load(bundle))
    # Assert
    assert (status["updates"], "update" in by_id(status)["F01"]) == (0, False)


def test_clew_style_32_character_hashes_are_accepted(tmp_path):
    # Arrange
    root, bundle = make_project(tmp_path, cited_hash_chars=32)
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    # Assert
    assert status["counts"]["verified"] == 2


def test_the_digest_changes_only_when_a_claim_changes(project):
    # Arrange
    root, bundle = project
    loaded = bundle_module.load(bundle)
    first = check_claims(loaded, project_root=root)["digest"]
    again = check_claims(loaded, project_root=root)["digest"]
    (root / "data" / "jobs.csv").write_text("month,ratio\n2026-10,1.25\n")
    # Act
    changed = check_claims(loaded, project_root=root)["digest"]
    # Assert
    assert (first == again, first == changed) == (True, False)


def test_a_claim_citing_no_source_is_unchecked_not_broken(tmp_path):
    # Arrange
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    shutil.copyfile(FIXTURE_PDF, bundle / "manuscript.pdf")
    (bundle / "claims.json").write_text(json.dumps(
        [{"claim_id": "c1", "file_path": "manuscript.pdf", "claim_type": "value"}]))
    # Act
    status = check_claims(bundle_module.load(bundle))
    # Assert
    assert (status["chain"], status["claims"][0]["status"]) == ("intact", "unchecked")


@pytest.mark.parametrize("state, checked", [("supported", "no_file"), ("not_checkable", None)])
def test_a_claim_resting_on_other_claims_has_no_file_to_recheck(tmp_path, state, checked):
    # Arrange
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    shutil.copyfile(FIXTURE_PDF, bundle / "manuscript.pdf")
    (bundle / "claims.json").write_text(json.dumps(
        [{"claim_id": "s1", "file_path": "manuscript.pdf", "claim_type": "text"}]))
    report = {"claims": [{"claim_id": "s1", "state": state}]}
    # Act
    status = check_claims(bundle_module.load(bundle), report=report)
    # Assert
    assert status["claims"][0].get("checked") == checked


@pytest.mark.parametrize("verification, reported", [
    ({}, "value"),
    ({"verification": {"verdict": "verified", "achieved_level": 1}}, "source"),
    ({"verification": {"verdict": "verified", "achieved_level": 2}}, "value"),
])
def test_what_the_paper_was_made_with_is_told_beside_the_check(project, verification, reported):
    # Arrange
    root, bundle = project
    entry = {"claim_id": "F01", "state": "supported", **verification}
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root, report={"claims": [entry]}))["F01"]
    # Assert
    assert claim.get("reported") == reported


def test_a_source_named_by_its_whole_path_is_out_of_reach_not_absent(project):
    # Arrange: an older provider wrote the path of the author's machine.
    _root, bundle = project
    claims = json.loads((bundle / "claims.json").read_text())
    claims["claims"][0]["source_file"] = "/somewhere/else/gdp.csv"
    (bundle / "claims.json").write_text(json.dumps(claims))
    report = {"claims": [{"claim_id": "F01", "state": "supported"}]}
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), report=report))["F01"]
    # Assert
    assert (claim["status"], claim.get("checked")) == ("unchecked", "unavailable")


def test_a_source_outside_the_roots_is_never_read(tmp_path):
    # Arrange
    root, bundle = make_project(tmp_path)
    claims = json.loads((bundle / "claims.json").read_text())
    claims["claims"][0]["source_file"] = "../../../../outside.csv"
    (tmp_path / "outside.csv").write_text("secret\n")
    (bundle / "claims.json").write_text(json.dumps(claims))
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root))["F01"]
    # Assert
    assert (claim["status"], "current_hash" in claim) == ("unchecked", False)


@pytest.mark.parametrize("report, expected", [
    (None, ("verified", "source")),  # only the file was compared
    ({"claims": [{"claim_id": "F01", "state": "supported", "reason": "Read again at B2."}]}, ("verified", "value")),
    ({"claims": [{"claim_id": "F01", "state": "no_evidence_graph"}]}, ("verified", "source")),
    ({"claims": [{"claim_id": "F01", "state": "not_checkable", "reason": "The place cannot be read."}]}, ("unchecked", None)),
])
def test_an_unchanged_file_is_not_a_compared_number(project, report, expected):
    # Arrange
    root, bundle = project
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root, report=report)
    claim = by_id(status)["F01"]
    # Assert
    assert ((claim["status"], claim.get("checked")), status["chain"]) == (expected, "intact")


def test_a_live_report_that_could_not_check_a_number_does_not_verify_it(project):
    # Arrange
    root, bundle = project
    live = write_live_report(root, bundle)
    live["claims"][0].update(state="not_checkable", reason="The place cannot be read.")
    # Act
    claims = by_id(check_claims(bundle_module.load(bundle), project_root=root, live=live))
    # Assert
    assert (claims["F01"]["status"], claims["F01"]["reason"], claims["F02"]["status"], claims["F02"]["checked"]) == (
        "unchecked", "The place cannot be read.", "verified", "value")


@pytest.mark.parametrize("state", ["no_evidence_graph", "a_state_of_a_later_version"])
@pytest.mark.parametrize(
    ("update", "expected"),
    [({"state": "same"}, ("verified", "source")), (None, ("unchecked", None))],
)
def test_a_live_report_verifies_a_number_only_where_it_compared_it(project, state, update, expected):
    # Arrange
    root, bundle = project
    live = write_live_report(root, bundle)
    live["claims"][0].update(state=state, update=update)
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root, live=live))["F01"]
    # Assert
    assert (claim["status"], claim.get("checked")) == expected


# ── The provider's live report (values re-read from the current sources) ──


def write_live_report(project: Path, bundle: Path) -> dict:
    """``evidence-report.live.json`` as a provider writes it: each value re-read now.

    A real (if small) provider: the value is the CSV's second-row last field of
    the project source, compared with the claim's stated value.
    """
    claims = json.loads((bundle / "claims.json").read_text())["claims"]
    entries = []
    for claim in claims:
        path = project / claim["project_source"]
        stated = float(claim["claim_value"])
        update = {"source": claim["project_source"], "cited_hash": claim["source_hash"],
                  "stated_value": stated}
        if not path.is_file():
            state = "not_checkable"
            update.update(state="missing", current_hash=None, current_value=None)
        else:
            current = _sha(path)
            value = float(path.read_text().splitlines()[1].split(",")[-1])
            same = current.startswith(claim["source_hash"])
            update.update(state="same" if same else "changed", current_hash=current,
                          current_value=value)
            state = "supported" if value == stated else "not_supported"
        entries.append({"claim_id": claim["claim_id"], "state": state,
                        "reason": f"re-read: {update['current_value']}",
                        "stated_value": stated, "update": update})
    report = {"live": True, "checked_at": "2026-12-17T01:00:00+00:00", "claims": entries}
    (bundle / "evidence-report.live.json").write_text(json.dumps(report))
    return report


def test_a_live_report_turns_a_changed_number_into_a_mismatch_with_old_and_new(project):
    # Arrange
    root, bundle = project
    (root / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
    live = write_live_report(root, bundle)
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root, live=live)
    claim = by_id(status)["F01"]
    # Assert
    assert (status["chain"], claim["status"], claim["stated_value"], claim["source_value"],
            claim["update"]["state"], claim["update"]["cited_value"],
            claim["update"]["current_value"], by_id(status)["F02"]["status"],
            status["values_checked_at"]) == (
        "broken", "value_mismatch", 101.5, 102.0, "changed", 101.5, 102.0, "verified",
        "2026-12-17T01:00:00+00:00")


def test_a_live_report_keeps_a_changed_source_with_the_same_number_verified(project):
    # Arrange: the file changed (a new row), the cited number did not.
    root, bundle = project
    (root / "data" / "gdp.csv").write_text("year,gdp\n2025,101.5\n2026,103.0\n")
    live = write_live_report(root, bundle)
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root, live=live))["F01"]
    # Assert
    assert (claim["status"], "update" in claim) == ("verified", False)


def test_a_live_report_says_a_removed_project_source_is_missing(project):
    # Arrange
    root, bundle = project
    (root / "data" / "jobs.csv").unlink()
    live = write_live_report(root, bundle)
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root, live=live))["F02"]
    # Assert
    assert (claim["status"], claim["update"]["state"]) == ("source_missing", "missing")


def test_a_broken_shipped_copy_outranks_the_live_report(project):
    # Arrange: the live report is happy, but the paper's own copy was altered.
    root, bundle = project
    live = write_live_report(root, bundle)
    (bundle / "sources" / "gdp.csv").write_text("tampered\n")
    # Act
    claim = by_id(check_claims(bundle_module.load(bundle), project_root=root, live=live))["F01"]
    # Assert
    assert claim["status"] == "source_changed"


# ── When the reader checks, and what a check costs ──


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (None, ["open", "visible", "focus", "button"]),
        (["open", "manual"], ["open", "button"]),
        ("open,visible,manual", ["open", "visible", "button"]),
        (["button", "interval:60", "bogus"], ["button", "interval:60"]),
        (["interval"], ["interval:30"]),
        (["interval:1", "interval:2"], ["interval:5"]),
        (["interval:x"], []),
        ([], []),
    ],
)
def test_the_hosts_triggers_are_read_in_canonical_form(given, expected):
    # Arrange
    from scitex_live_paper.evidence.live_check import normalize_triggers
    # Act
    found = normalize_triggers(given)
    # Assert
    assert found == expected


def test_an_unchanged_file_is_not_read_again(project):
    # Arrange: a first check remembers the hash under the file's identity.
    root, bundle = project
    loaded = bundle_module.load(bundle)
    check_claims(loaded, project_root=root)
    before = {name: when for name, (_hash, when) in _file_state._REMEMBERED.items() if name[0] == str(bundle)}
    # Act
    check_claims(loaded, project_root=root)
    after = {name: when for name, (_hash, when) in _file_state._REMEMBERED.items() if name[0] == str(bundle)}
    # Assert
    assert (len(before), after) == (2, before)


@pytest.mark.parametrize(
    ("given", "expected"),
    [(None, [1, 2]), ([3], [1, 3]), ("1,2,3", [1, 2, 3]), (["L4", "2"], [1, 2, 4]), ([0, 5, "x"], [1])],
)
def test_the_hosts_levels_are_read_as_1_to_4(given, expected):
    # Arrange
    from scitex_live_paper.evidence.live_check import normalize_levels
    # Act
    found = normalize_levels(given)
    # Assert
    assert found == expected


def _take_out_of_the_text(bundle: Path, gone: str, **more) -> None:
    """Record the numbers printed in the PDF, *gone* not being one of them."""
    record = json.loads((bundle / "claims.json").read_text())
    printed = [c for c in record["claims"] if c["claim_id"] != gone]
    printed[0].update(more)
    (bundle / "claims.json").write_text(json.dumps(record))
    place = {"page": 1, "bbox": [100, 100, 120, 112]}
    (bundle / "manuscript.pdf-anchors.json").write_text(json.dumps({
        "schema": "scitex-writer.pdf-anchors/v1",
        "pdf_sha256": _sha(bundle / "manuscript.pdf"),
        "anchors": {c["claim_id"]: place for c in printed}}))


def test_a_number_gone_from_the_text_is_not_counted_as_verified(project):
    # Arrange
    root, bundle = project
    _take_out_of_the_text(bundle, "F02")
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    # Assert
    assert (status["counts"]["verified"], by_id(status)["F02"]["in_text"]) == (1, False)


def test_the_source_of_a_number_gone_from_the_text_does_not_break_the_paper(project):
    # Arrange
    root, bundle = project
    _take_out_of_the_text(bundle, "F02")
    (bundle / "sources" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    # Assert
    assert status["chain"] == "intact"


def test_a_number_the_text_still_rests_on_breaks_the_chain(project):
    # Arrange: F01 stands in the text and rests on F02, which does not.
    root, bundle = project
    _take_out_of_the_text(bundle, "F02", supports=["F02"])
    (bundle / "sources" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
    # Act
    status = check_claims(bundle_module.load(bundle), project_root=root)
    # Assert
    assert status["chain"] == "broken"


@pytest.mark.parametrize("level, checked", [(1, "source"), (2, "value"), (3, "value")])
@pytest.mark.parametrize("which", ["report", "live"])
def test_a_supported_claim_was_compared_only_at_the_level_it_reached(project, which, level, checked):
    # Arrange: the provider supports both; F01 reached *level* only (1: the file is the recorded one).
    root, bundle = project
    said = write_live_report(root, bundle)
    said["claims"][0]["verification"] = {"verdict": "verified", "achieved_level": level}
    # Act
    claims = by_id(check_claims(bundle_module.load(bundle), project_root=root, **{which: said}))
    # Assert
    assert (claims["F01"]["checked"], claims["F02"]["checked"]) == (checked, "value")
