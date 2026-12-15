"""A bundle's optional supplement (``supplementary.pdf``), end to end in Python.

The loader places each claim in the supplement from the supplement's own
anchors file, the coverage scan reads both PDFs, ``validate`` checks the
supplement's sidecars, the static viewer carries both PDFs, and the one-file
export embeds both. A bundle without a supplement is unchanged.
"""

from __future__ import annotations

import hashlib
import json
import os

import pytest
from click.testing import CliRunner
from scitex_live_paper._cli.validate import _validate_bundle, validate_cmd
from scitex_live_paper.bundle import SUPPLEMENTARY_ANCHOR, load
from scitex_live_paper.coverage import scan_coverage
from scitex_live_paper.evidence.citations import (
    citation_entries,
    citation_report_names,
    merge_citation_entries,
)

from ._two_pdf_bundle import PLACES, write_two_pdf_bundle


@pytest.fixture
def two_pdf(tmp_path):
    return write_two_pdf_bundle(tmp_path / "bundle")


def _placements(bundle):
    return {
        claim.claim_id: (
            (claim.extras.get("anchor") or {}).get("page"),
            (claim.extras.get(SUPPLEMENTARY_ANCHOR) or {}).get("page"),
        )
        for claim in bundle.claims
    }


def test_each_claim_is_placed_in_the_documents_it_is_printed_in(two_pdf):
    # Arrange: the fixture's two PDFs and their anchors files.
    root = two_pdf
    # Act
    bundle = load(root)
    # Assert: (manuscript page, supplement page) per claim.
    assert (bundle.documents, _placements(bundle)) == (
        ["manuscript", "supplementary"],
        {
            "main_only": (1, None),
            "both": (2, 1),
            "supp_only": (None, 2),
            "unplaced": (None, None),
        },
    )


def test_a_bundle_without_a_supplement_loads_as_before(tmp_path):
    # Arrange
    root = write_two_pdf_bundle(tmp_path / "bundle", supplement=False)
    # Act
    bundle = load(root)
    # Assert
    assert (
        bundle.documents,
        bundle.supplementary_path,
        any(SUPPLEMENTARY_ANCHOR in c.extras for c in bundle.claims),
        _validate_bundle(bundle),
    ) == (["manuscript"], None, False, [])


def test_the_legacy_bundle_anchors_name_never_places_supplement_claims(two_pdf):
    # Arrange: only the legacy bundle-level name, carrying the supplement's sha.
    sidecar = two_pdf / "supplementary.pdf-anchors.json"
    (two_pdf / "pdf-anchors.json").write_text(sidecar.read_text())
    sidecar.unlink()
    # Act
    bundle = load(two_pdf)
    # Assert: no supplement placements, and the manuscript's stay its own.
    assert (
        bundle.supplementary_anchors_path,
        _placements(bundle)["supp_only"],
        _placements(bundle)["main_only"],
    ) == (None, (None, None), (1, None))


def test_a_stale_supplement_anchors_file_is_ignored_and_reported(two_pdf):
    # Arrange: anchors measured on other PDF bytes.
    sidecar = two_pdf / "supplementary.pdf-anchors.json"
    data = json.loads(sidecar.read_text())
    data["pdf_sha256"] = "0" * 64
    sidecar.write_text(json.dumps(data))
    # Act
    bundle = load(two_pdf)
    issues = _validate_bundle(bundle)
    # Assert
    assert (
        _placements(bundle)["supp_only"],
        any(
            "supplementary.pdf-anchors.json: pdf_sha256 does not match supplementary.pdf"
            in i
            for i in issues
        ),
    ) == ((None, None), True)


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs symlinks")
def test_a_linked_supplement_is_not_read(two_pdf, tmp_path):
    # Arrange: supplementary.pdf is a link to a file outside the bundle.
    outside = tmp_path / "elsewhere.pdf"
    (two_pdf / "supplementary.pdf").rename(outside)
    (two_pdf / "supplementary.pdf").symlink_to(outside)
    # Act
    bundle = load(two_pdf)
    issues = _validate_bundle(bundle)
    # Assert
    assert (
        bundle.supplementary_path,
        bundle.documents,
        "supplementary.pdf: not a regular file inside the bundle (ignored)" in issues,
    ) == (None, ["manuscript"], True)


def test_validate_passes_a_well_formed_two_pdf_bundle(two_pdf):
    # Arrange
    runner = CliRunner()
    # Act
    result = runner.invoke(validate_cmd, [str(two_pdf)])
    # Assert
    assert (result.exit_code, "no issues found" in result.output) == (0, True)


def test_validate_reports_supplement_sidecars_without_a_supplement(two_pdf):
    # Arrange
    (two_pdf / "supplementary.pdf").unlink()
    # Act
    issues = _validate_bundle(load(two_pdf))
    # Assert
    assert sorted(i.split(":")[0] for i in issues) == [
        "supplementary.pdf-anchors.json",
        "supplementary.pdf-citation-verification.json",
    ]


def test_validate_binds_the_supplement_citation_report_to_the_supplement(two_pdf):
    # Arrange: the supplement's report carries the manuscript's digest.
    report = two_pdf / "supplementary.pdf-citation-verification.json"
    data = json.loads(report.read_text())
    data["pdf_sha256"] = hashlib.sha256(
        (two_pdf / "manuscript.pdf").read_bytes()
    ).hexdigest()
    report.write_text(json.dumps(data))
    # Act
    issues = _validate_bundle(load(two_pdf))
    # Assert
    assert issues == [
        "supplementary.pdf-citation-verification.json: pdf_sha256 does not match "
        "supplementary.pdf (verdicts are ignored)"
    ]


def test_citation_report_names_follow_the_writer_and_keep_the_legacy_name():
    # Arrange
    names = ("manuscript.pdf", "supplementary.pdf")
    # Act
    found = (
        citation_report_names(names[0]),
        citation_report_names(names[1], legacy=False),
    )
    # Assert
    assert found == (
        ["manuscript.pdf-citation-verification.json", "citation-verification.json"],
        ["supplementary.pdf-citation-verification.json"],
    )


def test_a_reference_cited_in_both_documents_is_one_citation():
    # Arrange
    main = citation_entries(
        {"k1": {"status": "verified"}, "k2": {"status": "verified"}}
    )
    supplement = citation_entries(
        {"k2": {"status": "verified"}, "k3": {"status": "stub"}}
    )
    # Act
    merged = merge_citation_entries({"manuscript": main, "supplementary": supplement})
    # Assert
    assert {key: entry["documents"] for key, entry in merged.items()} == {
        "k1": ["manuscript"],
        "k2": ["manuscript", "supplementary"],
        "k3": ["supplementary"],
    }


@pytest.mark.parametrize("document", ["manuscript", "supplementary"])
def test_coverage_counts_a_claim_as_covering_only_its_own_document(two_pdf, document):
    # Arrange
    bundle = load(two_pdf)
    pdf = (two_pdf / f"{document}.pdf").read_bytes()
    # Act: the right placements, then the other document's placements.
    own = scan_coverage(pdf, bundle.claims, document=document)
    other = "supplementary" if document == "manuscript" else "manuscript"
    foreign = scan_coverage(
        pdf, _moved(bundle.claims, document, other), document=document
    )
    # Assert: every number is covered by its own document's claims, none by the other's.
    printed = sorted(text for _page, text in PLACES[document].values())
    reported = sorted(f["label"] for f in foreign["findings"] if f["kind"] == "number")
    assert ([f for f in own["findings"] if f["kind"] == "number"], reported) == (
        [],
        printed,
    )


def _moved(claims, document, other):
    """Copies of *claims* whose *document* placement is filed under *other*."""
    import copy

    keys = {"manuscript": "anchor", "supplementary": SUPPLEMENTARY_ANCHOR}
    moved = copy.deepcopy(claims)
    for claim in moved:
        claim.extras.pop(keys[other], None)
        if keys[document] in claim.extras:
            claim.extras[keys[other]] = claim.extras.pop(keys[document])
    return moved
