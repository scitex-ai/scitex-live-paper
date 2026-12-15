"""The reader's endpoints over a bundle with a supplement (no mocks).

A real Django test client against a real synthetic two-PDF bundle
(``_two_pdf_bundle``): ``bundle-info`` lists both PDFs, ``claims`` carries
each claim's place in the supplement and one verdict per cited reference
(no double counting), and ``claim-coverage`` scans both PDFs and names each
finding's document.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator

import pytest

pytest.importorskip("django")

from django.test import Client
from scitex_live_paper._comments import validate_comment
from scitex_live_paper._django import services

from ..._two_pdf_bundle import write_two_pdf_bundle


@pytest.fixture
def two_pdf_client(tmp_path) -> Iterator[Client]:
    snapshot = dict(os.environ)
    root = write_two_pdf_bundle(tmp_path / "bundle")
    os.environ["SCITEX_LIVE_PAPER_BUNDLE"] = str(root)
    services.clear_cache()
    try:
        yield Client()
    finally:
        os.environ.clear()
        os.environ.update(snapshot)
        services.clear_cache()


def test_bundle_info_lists_the_manuscript_and_the_supplement(two_pdf_client):
    # Arrange
    client = two_pdf_client
    # Act
    info = client.get("/api/bundle-info").json()
    # Assert
    assert info["documents"] == [
        {"doc_type": "manuscript", "name": "manuscript.pdf"},
        {"doc_type": "supplementary", "name": "supplementary.pdf"},
    ]


def test_claims_carry_their_place_in_the_supplement(two_pdf_client):
    # Arrange
    client = two_pdf_client
    # Act
    payload = client.get("/api/claims").json()
    # Assert
    placed = {
        c["claim_id"]: (c["extras"].get("supplementary_anchor") or {}).get("page")
        for c in payload["claims"]
    }
    assert (payload["documents"], placed) == (
        ["manuscript", "supplementary"],
        {"main_only": None, "both": 1, "supp_only": 2, "unplaced": None},
    )


def test_citation_verdicts_count_each_reference_once(two_pdf_client):
    # Arrange: k2 is cited in both PDFs; three citation claims are registered.
    client = two_pdf_client
    # Act
    payload = client.get("/api/claims").json()
    # Assert
    assert (
        sorted(payload["citation_verification"]),
        len(payload["citation_verification"]),
        len(payload["citations"]["items"]),
    ) == (["k1", "k2", "k3"], 3, 3)


def test_coverage_scans_both_pdfs_and_names_each_findings_document(two_pdf_client):
    # Arrange
    client = two_pdf_client
    # Act
    result = client.get("/api/claim-coverage").json()
    # Assert: every finding names its document; both documents were scanned.
    assert (
        sorted(result["documents"]),
        all(
            f["document"] in {"manuscript", "supplementary"} for f in result["findings"]
        ),
        result["state"],
    ) == (["manuscript", "supplementary"], True, "complete")


def test_a_supplement_page_note_names_its_document():
    # Arrange
    comment = {"body": "Check this", "target": {"page": 2, "document": "supplementary"}}
    # Act
    stored, error = validate_comment(comment)
    # Assert
    assert (error, stored["target"]) == (None, {"page": 2, "document": "supplementary"})


def test_a_note_on_an_unknown_document_is_refused():
    # Arrange
    comment = {"body": "Check this", "target": {"page": 2, "document": "appendix"}}
    # Act
    stored, error = validate_comment(comment)
    # Assert
    assert (stored, "comment.target.document" in error) == (None, True)


def test_the_claims_payload_is_json_serialisable_with_a_supplement(two_pdf_client):
    # Arrange
    client = two_pdf_client
    # Act
    body = client.get("/api/claims").content
    # Assert
    assert isinstance(json.loads(body)["claims"], list)
