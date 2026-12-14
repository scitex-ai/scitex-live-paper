"""Citation claims (claims.json ``citations``) reach the reader, only well-formed."""

from __future__ import annotations

import json
from types import SimpleNamespace

from scitex_live_paper._django.handlers._citation_claims import read_citation_claims

GOOD = {
    "claim_id": "good2013",
    "claim_type": "citation",
    "cite_key": "good2013",
    "status": "verified",
    "outcome": "matched",
    "checked": True,
    "reason": "The DOI resolves and the record matches the entry.",
    "reference": "Kucsko, G. (2013). Nanometre-scale thermometry in a living cell. Nature.",
    "doi": "10.1038/nature12373",
    "link": "https://doi.org/10.1038/nature12373",
    "file_path": "01_manuscript/contents/introduction.tex",
    "line_number": 3,
    "bib_file": "00_shared/bib_files/refs.bib",
    "bib_entry_sha256": "a" * 64,
    "check": {
        "resolver": "crossref-local",
        "checked_at": "2026-12-07T01:02:03+00:00",
        "fields": {
            "title": {
                "entry": "Nanometre-scale",
                "source": "Nanometre-scale",
                "match": True,
            },
            "authors": {"entry": "Kucsko, G.", "source": "G. Kucsko", "match": True},
            "year": {"entry": 2013, "source": 2013, "match": True},
        },
        "source": {"title": "Nanometre-scale", "authors": ["G. Kucsko"], "year": 2013},
    },
}


def _bundle(tmp_path, registry):
    (tmp_path / "claims.json").write_text(json.dumps(registry))
    return SimpleNamespace(root=tmp_path)


def test_a_citation_claim_passes_through_with_its_field_comparison(tmp_path):
    # Arrange
    bundle = _bundle(tmp_path, {"claims": [], "citations": [GOOD]})
    # Act
    item = read_citation_claims(bundle)["items"][0]
    # Assert
    assert [(f["field"], f["match"]) for f in item["fields"]] == [
        ("title", True),
        ("authors", True),
        ("year", True),
    ]


def test_counts_are_computed_from_the_listed_citations(tmp_path):
    # Arrange
    others = [
        dict(GOOD, cite_key="nodoi", status="suspect", checked=False),
        dict(GOOD, cite_key="wrong", status="failed"),
    ]
    bundle = _bundle(tmp_path, {"claims": [], "citations": [GOOD, *others]})
    # Act
    counts = read_citation_claims(bundle)["counts"]
    # Assert
    assert counts == {
        "total": 3,
        "checked": 2,
        "verified": 1,
        "suspect": 1,
        "failed": 1,
        "exception": 0,
    }


def test_a_hand_vouched_citation_is_kept_and_counted_as_an_exception(tmp_path):
    """A reference an author vouches for by hand (no DOI, no lookup finds it)
    is a declared exception, shown with its reason, never counted as verified."""
    # Arrange
    vouched = dict(
        GOOD,
        cite_key="romano2006",
        status="exception",
        outcome="manual",
        checked=False,
        doi=None,
        link=None,
        reason="Declared exception, verified by hand: proceedings, no DOI",
    )
    bundle = _bundle(tmp_path, {"claims": [], "citations": [GOOD, vouched]})
    # Act
    citations = read_citation_claims(bundle)
    # Assert
    assert (
        [i["status"] for i in citations["items"]],
        citations["counts"]["verified"],
        citations["counts"]["exception"],
    ) == (["verified", "exception"], 1, 1)


def test_a_non_https_link_is_dropped(tmp_path):
    # Arrange
    bundle = _bundle(tmp_path, {"citations": [dict(GOOD, link="javascript:alert(1)")]})
    # Act
    item = read_citation_claims(bundle)["items"][0]
    # Assert
    assert item["link"] is None


def test_an_entry_with_an_unknown_state_or_kind_is_dropped(tmp_path):
    # Arrange
    bundle = _bundle(
        tmp_path,
        {
            "citations": [
                dict(GOOD, status="resolved-ish"),
                dict(GOOD, claim_type="value"),
                "not an object",
            ]
        },
    )
    # Act
    items = read_citation_claims(bundle)["items"]
    # Assert
    assert items == []


def test_an_older_registry_without_citations_yields_none(tmp_path):
    # Arrange
    bundle = _bundle(tmp_path, {"claims": [{"claim_id": "c1"}]})
    # Act
    citations = read_citation_claims(bundle)
    # Assert
    assert (citations["items"], citations["counts"]["total"]) == ([], 0)


def test_the_registry_summary_and_meanings_pass_through(tmp_path):
    # Arrange
    bundle = _bundle(
        tmp_path,
        {
            "citations": [GOOD],
            "attestation": {
                "citation_counts": {
                    "text": "1 citation, 1 checked against their source"
                }
            },
            "legend": {
                "citations": {
                    "statuses": [
                        {"status": "verified", "meaning": "its DOI resolves."},
                        {"status": "exception", "meaning": "vouched for by hand."},
                        {"status": "resolved-ish", "meaning": "never shown"},
                    ]
                }
            },
        },
    )
    # Act
    citations = read_citation_claims(bundle)
    # Assert
    assert (citations["summary"], citations["meanings"]) == (
        "1 citation, 1 checked against their source",
        {"verified": "its DOI resolves.", "exception": "vouched for by hand."},
    )
