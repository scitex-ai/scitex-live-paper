"""Run claim-summary.js (claims per Key state and per kind) with Node."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
MODULE = (
    Path(__file__).resolve().parents[2]
    / "src/scitex_live_paper/_django/static/live_paper/js/claim-summary.js"
)
SCRIPT = """
import fs from 'node:fs';

// From its file, so its own imports (./i18n.js) resolve.
const summary = await import(new URL('file://' + process.argv[1]).href);
const [name, args] = JSON.parse(process.argv[2]);
process.stdout.write(JSON.stringify(summary[name](...args)));
"""

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(name, *args):
    command = [
        NODE,
        "--input-type=module",
        "-e",
        SCRIPT,
        str(MODULE),
        json.dumps([name, args]),
    ]
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=10, check=True
    )
    return json.loads(completed.stdout)


def test_the_registry_resolved_group_wins_over_the_raw_status():
    # Arrange: verified, but its chain has a hand-declared step (an exception).
    claim = {"status": "verified", "extras": {"display_group": "exception"}}
    # Act
    group = run("claimGroup", claim, {})
    # Assert
    assert group == "exception"


def test_the_legend_status_map_then_the_readers_own_map_decide():
    # Arrange: no resolved group; the legend maps "unsourced" to suspect.
    legend_groups = {"unsourced": "suspect", "stale": "failed"}
    statuses = ["unsourced", "stale", "mismatch", "frozen", "registered", None]
    # Act
    groups = [run("claimGroup", {"status": s}, legend_groups) for s in statuses]
    # Assert: an unknown group name from the data is never used.
    assert groups == ["suspect", "failed", "failed", "verified", "suspect", "suspect"]


def test_an_unknown_group_name_falls_back_to_the_status():
    # Arrange: a resolved group outside the Key's four, and a bad legend map.
    claim = {"status": "mismatch", "extras": {"display_group": "purple"}}
    # Act
    group = run("claimGroup", claim, {"mismatch": "<b>"})
    # Assert
    assert group == "failed"


def test_claims_are_counted_per_key_state_and_per_present_kind():
    # Arrange
    claims = [
        {"status": "verified", "claim_type": "value"},
        {"status": "verified", "claim_type": "statistic"},
        {"status": "registered", "claim_type": "Statistic"},
        {"status": "mismatch", "claim_type": "text"},
        {"status": "verified", "claim_type": "figure", "display_group": "exception"},
        {"status": "verified", "claim_type": "chart"},
    ]
    # Act
    summary = run("summarizeClaims", claims, {"display_groups": {}})
    # Assert: all four states always; kinds only when present, Key/tab order.
    assert summary == {
        "total": 6,
        "groups": {"verified": 3, "suspect": 1, "failed": 1, "exception": 1},
        "kinds": [
            ["sentence", "Sentences", 1],
            ["value", "Values", 1],
            ["statistic", "Statistics", 2],
            ["figure", "Figures", 1],
            ["other", "Other", 1],
        ],
    }


def test_no_claims_count_nothing():
    # Arrange: a payload without a claims list or a legend.
    claims, legend = None, None
    # Act
    summary = run("summarizeClaims", claims, legend)
    # Assert
    assert summary == {
        "total": 0,
        "groups": {"verified": 0, "suspect": 0, "failed": 0, "exception": 0},
        "kinds": [],
    }


def test_kind_stats_count_verified_over_total_per_kind():
    # Arrange: two values (one verified, one failed), one verified sentence,
    # and a verified value the registry resolved to exception.
    claims = [
        {"claim_type": "value", "status": "verified"},
        {"claim_type": "value", "status": "mismatch"},
        {"claim_type": "text", "status": "verified"},
        {"claim_type": "value", "status": "verified", "display_group": "exception"},
    ]
    # Act
    stats = run("kindStats", claims, {})
    # Assert
    assert stats == {
        "all": {"verified": 2, "total": 4},
        "kinds": {
            "value": {"verified": 1, "total": 3},
            "sentence": {"verified": 1, "total": 1},
        },
    }


def test_citation_stats_count_verified_over_total_citations():
    # Arrange: citations are their own kind (claims API `citations.items`).
    citations = {
        "items": [
            {"cite_key": "a", "status": "verified"},
            {"cite_key": "b", "status": "suspect"},
            {"cite_key": "c", "status": "failed"},
        ]
    }
    # Act
    stats = run("citationStats", citations)
    # Assert
    assert stats == {"verified": 1, "total": 3}


def test_totals_line_names_claims_and_citations_apart():
    # Arrange
    # Act
    lines = [run("totalsText", 93, 12), run("totalsText", 1, 1), run("totalsText", 4, 0)]
    # Assert
    assert lines == ["93 claims · 12 citations", "1 claim · 1 citation", "4 claims"]


def test_citations_never_change_the_claim_counts():
    # Arrange: a citation-shaped entry is not a claim and is not in `claims`.
    claims = [{"claim_type": "value", "status": "verified"}]
    # Act
    summary = run("summarizeClaims", claims, {})
    # Assert
    assert summary["total"] == 1


@pytest.mark.parametrize(("live", "group"), [
    ({"status": "verified", "checked": "value"}, "verified"),
    ({"status": "verified", "checked": "source"}, "verified"),
    ({"status": "source_changed"}, "changed"),
    ({"status": "source_missing"}, "changed"),
    ({"status": "value_mismatch"}, "failed"),
    ({"status": "unchecked", "cited_hash": "3f81"}, "suspect"),
    ({"status": "unchecked", "cited_hash": None}, "verified"),
    ({"status": "unchecked", "cited_hash": "3f81", "checked": "unavailable"}, "verified"),
    ({"status": "unchecked", "checked": "no_file"}, "verified"),
    (None, "verified"),
])
def test_what_the_live_check_found_goes_before_the_stored_state(live, group):
    # Arrange
    claim = {"status": "verified", "live": live}
    # Act
    found = run("claimGroup", claim, {})
    # Assert
    assert found == group


@pytest.mark.parametrize(("stored", "live", "group"), [
    # Registered means never checked: a check that compared the number decides.
    ({"status": "registered"}, {"status": "verified", "checked": "value"}, "verified"),
    ({"status": "registered", "display_group": "suspect"}, {"status": "verified", "checked": "value"}, "verified"),
    ({"status": "registered"}, {"status": "verified", "checked": "source"}, "suspect"),
    ({"status": "registered"}, {"status": "unchecked", "checked": "unavailable", "reported": "value"}, "verified"),
    ({"status": "registered"}, {"status": "unchecked", "checked": "unavailable", "reported": "source"}, "suspect"),
    ({"status": "registered"}, {"status": "unchecked", "checked": "unavailable"}, "suspect"),
    # What was found when the paper was made is not undone by comparing the number.
    ({"status": "mismatch"}, {"status": "verified", "checked": "value"}, "failed"),
    ({"status": "suspect"}, {"status": "verified", "checked": "value"}, "suspect"),
    ({"status": "registered", "extras": {"resolved_status": "unsourced"}}, {"status": "verified", "checked": "value"}, "suspect"),
    ({"status": "verified", "display_group": "exception"}, {"status": "verified", "checked": "value"}, "exception"),
])
def test_a_check_just_made_decides_for_a_claim_never_checked_before(stored, live, group):
    # Arrange
    claim = {**stored, "live": live}
    # Act
    found = run("claimGroup", claim, {})
    # Assert
    assert found == group


def test_a_stored_failure_stays_one_when_its_source_changes():
    # Arrange
    claim = {"status": "mismatch", "live": {"status": "source_changed"}}
    # Act
    found = run("claimGroup", claim, {})
    # Assert
    assert found == "failed"


APPLIED = """
import fs from 'node:fs';
const summary = await import(new URL('file://' + process.argv[1]).href);
const [claims, status] = JSON.parse(process.argv[2]);
summary.applyLiveStatus(claims, status);
process.stdout.write(JSON.stringify(Object.fromEntries(claims.map((c) => [c.claim_id, summary.claimGroup(c)]))));
"""


def test_what_rests_on_a_broken_number_is_suspect_over_any_number_of_steps():
    # Arrange: S1 -> F02 (changed), S2 -> S1, S3 -> F01 (unchanged), A <-> B rest on each other only.
    def claim(claim_id, *supports):
        return {"claim_id": claim_id, "status": "verified", "extras": {"supports": list(supports)}}

    claims = [claim("S2", "S1", "cite:x"), claim("S1", "F02"), claim("S3", "F01", "file:a.yaml"),
              claim("A", "B"), claim("B", "A"), claim("F01"), claim("F02")]
    status = {"claims": [{"claim_id": "F01", "status": "verified"}, {"claim_id": "F02", "status": "source_changed"},
                         {"claim_id": "S1", "status": "unchecked", "checked": "no_file"}]}
    # Act
    done = subprocess.run([NODE, "--input-type=module", "-e", APPLIED, str(MODULE), json.dumps([claims, status])],
                          capture_output=True, text=True, timeout=10, check=True)
    # Assert
    assert json.loads(done.stdout) == {"S2": "suspect", "S1": "suspect", "S3": "verified", "A": "verified",
                                       "B": "verified", "F01": "verified", "F02": "changed"}
