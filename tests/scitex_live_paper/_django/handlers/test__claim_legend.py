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


_STATUS = {"status": "verified", "color": "2da44e", "label": "verified — ok"}


def test_the_registry_attribution_passes_through_when_present(tmp_path):
    # Arrange: the credit line a provenance registry writes beside its legend.
    bundle = _bundle(
        tmp_path,
        {
            "legend": {
                "statuses": [_STATUS],
                "attribution": {
                    "text": "Provenance marks provided by Tool v1.2.3",
                    "url": "https://example.org/tool",
                    "tool": "tool",
                    "version": "1.2.3",
                },
            }
        },
    )
    # Act
    attribution = read_claim_legend(bundle)["attribution"]
    # Assert: only what the Key shows.
    assert attribution == {
        "text": "Provenance marks provided by Tool v1.2.3",
        "url": "https://example.org/tool",
        "icon": None,
        "address": None,
    }


def test_a_legend_without_attribution_has_no_attribution_key(tmp_path):
    # Arrange: an older registry that writes no credit line.
    bundle = _bundle(tmp_path, {"legend": {"statuses": [_STATUS]}})
    # Act
    legend = read_claim_legend(bundle)
    # Assert
    assert "attribution" not in legend


def test_a_non_https_attribution_link_is_dropped_but_the_text_stays(tmp_path):
    # Arrange: a script address in place of a project page.
    bundle = _bundle(
        tmp_path,
        {
            "legend": {
                "statuses": [_STATUS],
                "attribution": {"text": "Provided by X", "url": "javascript:alert(1)"},
            }
        },
    )
    # Act
    attribution = read_claim_legend(bundle)["attribution"]
    # Assert
    assert attribution == {"text": "Provided by X", "url": None, "icon": None, "address": None}


def test_the_short_address_passes_through_for_the_key(tmp_path):
    # Arrange: the registry's project page in its short written form.
    bundle = _bundle(
        tmp_path,
        {
            "legend": {
                "statuses": [_STATUS],
                "attribution": {"text": "Provided by X", "address": "github.com/org/tool"},
            }
        },
    )
    # Act
    address = read_claim_legend(bundle)["attribution"]["address"]
    # Assert
    assert address == "github.com/org/tool"


def test_an_address_that_is_not_host_and_path_is_dropped(tmp_path):
    # Arrange: markup in place of an address.
    bundle = _bundle(
        tmp_path,
        {
            "legend": {
                "statuses": [_STATUS],
                "attribution": {"text": "Provided by X", "address": "<b>x</b>"},
            }
        },
    )
    # Act
    address = read_claim_legend(bundle)["attribution"]["address"]
    # Assert
    assert address is None


def test_an_attribution_without_text_is_not_shown(tmp_path):
    # Arrange
    bundle = _bundle(
        tmp_path,
        {
            "legend": {
                "statuses": [_STATUS],
                "attribution": {"text": "  ", "url": "https://example.org/"},
            }
        },
    )
    # Act
    legend = read_claim_legend(bundle)
    # Assert
    assert "attribution" not in legend


_ICON = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciLz4="


def _icon_of(tmp_path, icon):
    bundle = _bundle(
        tmp_path,
        {
            "legend": {
                "statuses": [_STATUS],
                "attribution": {"text": "Provided by X", "icon": icon},
            }
        },
    )
    return read_claim_legend(bundle)["attribution"]["icon"]


def test_an_inline_svg_icon_passes_through(tmp_path):
    # Arrange
    # Act
    icon = _icon_of(tmp_path, _ICON)
    # Assert
    assert icon == _ICON


def test_an_icon_that_is_not_inline_svg_is_dropped(tmp_path):
    # Arrange: a remote address and an inline HTML document.
    # Act
    icons = [
        _icon_of(tmp_path, "https://example.org/x.svg"),
        _icon_of(tmp_path, "data:text/html;base64,PHNjcmlwdD4="),
    ]
    # Assert
    assert icons == [None, None]
