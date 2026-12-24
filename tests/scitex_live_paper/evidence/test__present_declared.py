"""A value behind a step declared by hand is never listed as supported by evidence.

Report 1.7.0 ``declared_exception`` -> packet 1.6.0 ``declared``. The site is
rendered from a real report; the reader's modules run in Node (no mocks).
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
from scitex_live_paper.evidence import (
    ContractError,
    build_review_packet,
    find_claim,
    iter_entries,
    review_text,
    schema_path,
    validate_report,
)
from scitex_live_paper.evidence._present_packet import with_present
from scitex_live_paper.evidence._supports import claim_supports

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _reference_provider import (  # noqa: F401
    ref_bundle,
    ref_project,
    ref_report,
)

WHY = "copied by hand from the notebook"
JS = Path(__file__).resolve().parents[3] / "src/scitex_live_paper/_django/static/live_paper/js"
NODE = shutil.which("node")


@pytest.fixture
def declared_report(ref_report):
    """The reference report; its one supported claim (auc) rests on a hand-made step."""
    report = copy.deepcopy(ref_report)
    report["schema_version"] = "1.7.0"
    claim = next(c for c in report["claims"] if c["claim_id"] == "auc")
    claim["declared_exception"] = {"reason": WHY, "steps": ["read_notebook"]}
    claim["verification"] = {"verdict": "verified", "achieved_level": 2}
    return report


@pytest.fixture
def declared_site(tmp_path, ref_bundle, ref_project, declared_report):
    from scitex_live_paper._cli.render import render_site

    file = tmp_path / "declared.json"
    file.write_text(json.dumps(declared_report))
    render_site(ref_bundle, tmp_path / "site", evidence_report=file, evidence_root=ref_project)
    return tmp_path / "site"


def test_packet_lists_the_claim_under_declared_only(declared_report):
    # Arrange
    packet = build_review_packet(declared_report)
    # Act
    where = [k for k in ("needs_inspection", "declared", "supported")
             if "auc" in [e["claim_id"] for e in packet[k]]]
    # Assert
    assert where == ["declared"]


def test_the_claim_is_not_counted_as_supported(declared_report):
    # Arrange
    packet = build_review_packet(declared_report)
    # Act
    counts = (packet["counts"]["declared_exception"], packet["counts"]["supported"])
    # Assert
    assert counts == (1, 0)


def test_the_reason_shown_is_the_authors_own(declared_report):
    # Arrange
    packet = build_review_packet(declared_report)
    # Act
    entry = find_claim(packet, "auc")
    # Assert
    assert (entry["symbol"], entry["reason"]) == ("†", WHY)


def test_the_packet_conforms_to_its_schema(declared_report):
    # Arrange
    schema = json.loads(Path(schema_path()).with_name("review-packet.schema.json").read_text())
    # Act
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(build_review_packet(declared_report)))
    # Assert
    assert errors == []


def test_the_report_conforms_to_its_schema(declared_report):
    # Arrange
    schema = json.loads(Path(schema_path()).read_text())
    # Act
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(declared_report))
    # Assert
    assert errors == []


@pytest.mark.parametrize("bad", [None, {}, {"reason": " "}, {"reason": WHY, "steps": "one"}])
def test_a_malformed_declaration_is_refused(declared_report, bad):
    # Arrange
    declared_report["claims"][0]["declared_exception"] = bad
    # Act
    refused = pytest.raises(ContractError)
    # Assert
    with refused:
        validate_report(declared_report)


def test_a_failing_claim_stays_under_needs_inspection(declared_report):
    # Arrange
    claim = next(c for c in declared_report["claims"] if c["claim_id"] == "n_rows")
    claim["declared_exception"] = {"reason": WHY}
    # Act
    entry = find_claim(build_review_packet(declared_report), "n_rows")
    # Assert
    assert (entry["state"], entry["needs_inspection"]) == ("not_supported", True)


def test_review_text_names_the_group_with_its_count(declared_report):
    # Arrange
    text = review_text(build_review_packet(declared_report))
    # Act
    titles = re.findall(r"^== (.+) ==$", text, re.M)
    # Assert
    assert titles[1:] == ["DECLARED BY HAND, NOT RE-RUN (1)", "SUPPORTED (0)"]


@pytest.mark.parametrize("found, state", [
    ("as_recorded", "declared_exception"),
    ("verified", "declared_exception"),
    ("changed", "not_supported"),
    ("mismatch", "not_supported"),
])
def test_the_present_view_never_calls_it_supported(declared_report, found, state):
    # Arrange
    packet = build_review_packet(declared_report)
    status = {"claims": [{"claim_id": "auc", "present": {"state": found, "say": {"en": "now"}}}]}
    # Act
    now = with_present(packet, status)
    # Assert
    assert (find_claim(now, "auc")["state"], now["supported"]) == (state, [])


def test_the_present_view_loses_no_claim(declared_report):
    # Arrange
    packet = build_review_packet(declared_report)
    # Act
    now = with_present(packet, None)
    # Assert
    assert len(list(iter_entries(now))) == len(declared_report["claims"])


def test_the_spines_still_read_its_graph(declared_report):
    # Arrange
    claim = next(c for c in declared_report["claims"] if c["claim_id"] == "auc")
    claim["graph"]["nodes"].append({"id": "u", "kind": "claim", "label": "n_rows", "state": "supported"})
    claim["graph"]["edges"].append({"source": "u", "target": "c", "kind": "supports"})
    # Act
    supports = claim_supports(iter_entries(build_review_packet(declared_report)))
    # Assert
    assert "auc" in supports


@pytest.mark.parametrize("page", ["claims.html", "paper.html", "viewer.html"])
def test_no_page_marks_the_claim_as_supported(declared_site, page):
    # Arrange
    html = (declared_site / page).read_text(encoding="utf-8")
    # Act
    tags = [t for t in re.findall(r"<[^>]+>", html) if 'data-claim-id="auc"' in t]
    # Assert
    assert [t for t in tags if 'data-support="supported"' in t] == []


def test_claims_page_has_the_group_with_its_count(declared_site):
    # Arrange
    html = (declared_site / "claims.html").read_text(encoding="utf-8")
    # Act
    heads = re.findall(r"<h2 id=\"[a-z-]+-h\">([^<]+)</h2>", html)
    # Assert
    assert heads == ["Needs inspection (4)", "Declared by hand, not re-run (1)", "Supported by evidence (0)"]


def test_the_page_data_carries_the_state(declared_site):
    # Arrange
    packet = json.loads((declared_site / "review.json").read_text())
    # Act
    states = {e["claim_id"]: e["state"] for e in iter_entries(packet)}
    # Assert
    assert states["auc"] == "declared_exception"


def _node(module: str, call: str):
    code = f"const m = await import({json.dumps((JS / module).as_uri())});" \
           f"process.stdout.write(JSON.stringify({call}) ?? 'null');"
    done = subprocess.run([NODE, "--experimental-default-type=module", "--input-type=module", "-e", code],
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_the_reader_knows_the_declared_claims():
    # Arrange
    packet = json.dumps({"declared": [{"claim_id": "auc", "state": "declared_exception", "symbol": "†"}]})
    # Act
    label = _node("claim-order.js", f"m.shortStateLabel(m.evidenceIndex({packet}).get('auc'))")
    # Assert
    assert label == "† Declared by hand"


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_the_reader_shows_no_verified_chip():
    # Arrange
    entry = json.dumps({"state": "declared_exception", "verification": {"verdict": "verified", "achieved_level": 2}})
    # Act
    chip = _node("verification.js", f"m.verificationChip({entry}, null)")
    # Assert
    assert chip is None


def test_claims_page_writes_no_line_number_that_is_not_known(tmp_path, ref_bundle, ref_project, declared_report):
    # Arrange
    from scitex_live_paper._cli.render import render_site

    next(c for c in declared_report["claims"] if c["claim_id"] == "auc")["location"]["line"] = None
    file = tmp_path / "no-line.json"
    file.write_text(json.dumps(declared_report))
    # Act
    render_site(ref_bundle, tmp_path / "site", evidence_report=file, evidence_root=ref_project)
    # Assert
    assert ":None" not in (tmp_path / "site" / "claims.html").read_text(encoding="utf-8")
