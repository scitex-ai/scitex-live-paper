"""A claim's honest verdict (``verification``) reaches the review packet (no mocks).

The blocks are written the way scitex-clew writes them (``verdict_of``:
``verdict``, ``achieved_level``, ``reason`` / ``label`` in en and ja). When
scitex-clew's develop tree (verification levels, #393) is importable, one test
uses its own ``verdict_of`` output too.
"""

from __future__ import annotations

import json

import jsonschema
import pytest

from scitex_live_paper.evidence import build_review_packet, iter_entries, schema_path
from scitex_live_paper.evidence._packet import verification_block


def _claim(claim_id, state, verification=None):
    claim = {"claim_id": claim_id, "location": {"file": "paper.tex", "line": 1},
             "state": state, "reason": "recorded"}
    if verification is not None:
        claim["verification"] = verification
    return claim


def _report(*claims):
    return {"schema": "scitex-live-paper.evidence-report", "schema_version": "1.6.0",
            "provider": {"name": "clew", "version": "0.99"}, "claims": list(claims)}


VERIFIED = {"verdict": "verified", "achieved_level": 2,
            "reason": {"en": "the stated value matches the source", "ja": "記載の値が元資料と一致"},
            "label": {"en": "Verified at level 2 (value): ...", "ja": "レベル2で確認済み（値）：記載の値が元資料と一致"}}
UNVERIFIABLE = {"verdict": "unverifiable", "achieved_level": 0,
                "reason": {"en": "the source file changed", "ja": "元資料が変わった"},
                "label": {"en": "Link cannot be proven (the source file changed); the result may still be right",
                          "ja": "つながりを確認できません（元資料が変わった）。結果が誤りとは限りません"}}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (VERIFIED, {"verdict": "verified", "achieved_level": 2,
                    "reason": VERIFIED["reason"], "label": VERIFIED["label"]}),
        ({"status": "contradicted", "achieved_level": 3, "time": "2026-12-17T01:00:00+09:00"},
         {"verdict": "contradicted", "achieved_level": 3, "checked_at": "2026-12-17T01:00:00+09:00"}),
        ({"verdict": "unverifiable", "achieved_level": 2}, {"verdict": "unverifiable", "achieved_level": 0}),
        ({"verdict": "verified", "achieved_level": 9}, {"verdict": "verified", "achieved_level": 0}),
        ({"verdict": "passed"}, None),
        ("verified", None),
        (None, None),
    ],
)
def test_a_verification_block_is_read_honestly(raw, expected):
    # Arrange
    block = raw
    # Act
    found = verification_block(block)
    # Assert
    assert found == expected


def test_the_packet_carries_the_verdict_and_keeps_state_as_the_fallback():
    # Arrange
    report = _report(_claim("a", "supported", VERIFIED), _claim("b", "not_checkable", UNVERIFIABLE),
                     _claim("c", "supported"))
    # Act
    packet = build_review_packet(report)
    entries = {e["claim_id"]: e for e in iter_entries(packet)}
    schema = json.loads(schema_path().with_name("review-packet.schema.json").read_text())
    jsonschema.validate(packet, schema)
    # Assert
    assert ([entries[c].get("verification", {}).get("verdict") for c in "abc"],
            entries["c"]["state"]) == (["verified", "unverifiable", None], "supported")


def test_clews_own_verdicts_pass_through():
    # Arrange: scitex-clew develop (verification levels); skipped on older releases.
    levels = pytest.importorskip("scitex_clew._levels._vocabulary")
    label = levels.label("unverifiable", 0, "the source file changed", "元資料が変わった")
    raw = {"verdict": "unverifiable", "achieved_level": 0,
           "reason": {"en": "the source file changed", "ja": "元資料が変わった"}, "label": label}
    # Act
    block = verification_block(raw)
    # Assert
    assert (block["verdict"], block["label"]["ja"].endswith("結果が誤りとは限りません")) == ("unverifiable", True)
