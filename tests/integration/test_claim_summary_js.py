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


def claim(group, **fields):
    """A claim as api/claims gives it: with the one present state the server found."""
    return {"present": {"state": "x", "group": group}, **fields}


def test_claims_are_counted_per_present_state_and_per_kind():
    # Arrange: the raw status is not asked.
    claims = [
        claim("verified", claim_type="value", status="mismatch"),
        claim("verified", claim_type="statistic"),
        claim("suspect", claim_type="Statistic"),
        claim("failed", claim_type="text", status="verified"),
        claim("exception", claim_type="figure"),
        claim("changed", claim_type="chart"),
        claim("unchecked", claim_type="chart"),
    ]
    # Act
    summary = run("summarizeClaims", claims)
    # Assert: the Key's four always, the others while a claim is in them; kinds only when present.
    assert summary == {
        "total": 7,
        "groups": {"verified": 2, "suspect": 1, "failed": 1, "exception": 1, "changed": 1, "unchecked": 1},
        "kinds": [
            ["sentence", "Sentences", 1],
            ["value", "Values", 1],
            ["statistic", "Statistics", 2],
            ["figure", "Figures", 1],
            ["other", "Other", 2],
        ],
    }


@pytest.mark.parametrize("present", [None, {}, {"group": "purple"}])
def test_a_claim_the_server_said_nothing_of_is_never_counted_as_verified(present):
    # Arrange
    claims = [{"claim_type": "value", "status": "verified", "present": present}]
    # Act
    groups = run("summarizeClaims", claims)["groups"]
    # Assert
    assert groups == {"verified": 0, "suspect": 0, "failed": 0, "exception": 0, "recorded": 1}


def test_no_claims_count_nothing():
    # Arrange: a payload without a claims list.
    claims = None
    # Act
    summary = run("summarizeClaims", claims)
    # Assert
    assert summary == {
        "total": 0,
        "groups": {"verified": 0, "suspect": 0, "failed": 0, "exception": 0},
        "kinds": [],
    }


def test_kind_stats_count_verified_over_total_per_kind():
    # Arrange
    claims = [
        claim("verified", claim_type="value"),
        claim("changed", claim_type="value", status="verified"),
        claim("verified", claim_type="text"),
        claim("exception", claim_type="value", status="verified"),
    ]
    # Act
    stats = run("kindStats", claims)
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
    claims = [claim("verified", claim_type="value")]
    # Act
    summary = run("summarizeClaims", claims)
    # Assert
    assert summary["total"] == 1


APPLIED = """
const present = await import(new URL('file://' + process.argv[1]).href);
const [claims, answers] = JSON.parse(process.argv[2]);
const seen = [];
present.startPresent(claims);
const look = () => seen.push([claims.map((c) => present.presentGroup(c)), present.fileGroup('k'), present.groupOf('a')]);
look();
for (const answer of answers) { present.applyPresent(claims, answer); look(); }
process.stdout.write(JSON.stringify(seen));
"""


def applied(claims, *answers):
    done = subprocess.run([NODE, "--input-type=module", "-e", APPLIED, str(MODULE.with_name("present.js")),
                           json.dumps([claims, answers])], capture_output=True, text=True, timeout=10, check=True)
    return json.loads(done.stdout)


def _answer(group, file):
    return {"files": {"k": {"state": file}}, "claims": [{"claim_id": "a", "present": {"state": "x", "group": group}}]}


def test_the_reader_shows_the_servers_state_and_goes_back_with_it():
    # Arrange
    claims = [claim("checking", claim_id="a", status="verified")]
    # Act
    seen = applied(claims, _answer("changed", "changed"), _answer("verified", "unchanged"))
    # Assert
    assert seen == [[["checking"], "checking", "checking"], [["changed"], "changed", "changed"],
                    [["verified"], "verified", "verified"]]


def test_without_an_answer_nothing_stays_checking_and_nothing_turns_green():
    # Arrange
    claims = [claim("checking", claim_id="a", status="verified"), claim("failed", claim_id="b")]
    # Act
    seen = applied(claims, None)
    # Assert
    assert seen[1] == [["recorded", "failed"], "recorded", "recorded"]
