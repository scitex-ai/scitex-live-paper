"""The claim registry's display legend reaches the reader, and only well-formed parts of it."""

from __future__ import annotations

import json
from types import SimpleNamespace

from scitex_live_paper._django.handlers._claim_legend import read_claim_legend


def _bundle(tmp_path, registry):
    (tmp_path / "claims.json").write_text(json.dumps(registry))
    return SimpleNamespace(root=tmp_path)


def test_the_writer_palette_groups_and_labels_pass_through(tmp_path):
    # Arrange: the shape scitex-writer exports.
    bundle = _bundle(
        tmp_path,
        {
            "claims": [],
            "display_palette": {"verified": "2da44e", "suspect": "#D29922"},
            "display_groups": {"registered": "suspect", "mismatch": "failed"},
            "legend": {
                "statuses": [
                    {
                        "status": "verified",
                        "color": "2da44e",
                        "label": "verified — matches its source",
                    }
                ]
            },
        },
    )
    # Act
    legend = read_claim_legend(bundle)
    # Assert
    assert legend == {
        "display_palette": {"verified": "2da44e", "suspect": "d29922"},
        "display_groups": {"registered": "suspect", "mismatch": "failed"},
        "statuses": [
            {
                "status": "verified",
                "label": "verified — matches its source",
                "color": "2da44e",
                "meaning": None,
            }
        ],
    }


def test_a_status_meaning_passes_through_when_the_registry_writes_one(tmp_path):
    # Arrange: a legend entry with the plain `meaning` line beside its label.
    bundle = _bundle(
        tmp_path,
        {
            "claims": [],
            "legend": {
                "statuses": [
                    {
                        "status": "suspect",
                        "color": "d29922",
                        "label": "suspect — not confirmed yet.",
                        "meaning": "not confirmed yet.",
                    },
                    {"status": "failed", "label": "failed", "meaning": 7},
                ]
            },
        },
    )
    # Act
    statuses = read_claim_legend(bundle)["statuses"]
    # Assert: a non-string meaning is dropped, not shown.
    assert [(entry["status"], entry["meaning"]) for entry in statuses] == [
        ("suspect", "not confirmed yet."),
        ("failed", None),
    ]


def test_malformed_entries_are_dropped_and_no_legend_is_empty(tmp_path):
    # Arrange: a colour that is not a hex, a CSS-injection group name, and a bare list registry.
    odd = _bundle(
        tmp_path,
        {
            "claims": [],
            "display_palette": {
                "verified": "red;background:url(x)",
                "bad name": "2da44e",
            },
            "legend": {"statuses": [{"status": "verified"}, "x"]},
        },
    )
    bare = tmp_path / "bare"
    bare.mkdir()
    # Act
    dropped = read_claim_legend(odd)
    (bare / "claims.json").write_text("[]")
    none = read_claim_legend(SimpleNamespace(root=bare))
    # Assert
    assert (dropped, none) == ({}, {})
