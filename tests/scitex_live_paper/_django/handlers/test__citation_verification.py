"""Citation verdicts are read only for the PDF they were recorded against."""

import json
from types import SimpleNamespace

from scitex_live_paper._django.handlers._citation_verification import (
    read_citation_verification,
)
from scitex_live_paper.evidence.citations import CITATION_REPORT, citation_verification

STATES = {
    state: {"status": state} for state in ("verified", "stub", "unverified", "unknown")
}


def _bundle(tmp_path):
    pdf = tmp_path / "manuscript.pdf"
    pdf.write_bytes(b"first manuscript")
    report = citation_verification(pdf, {**STATES, "invalid": {"status": "guessed"}})
    (tmp_path / CITATION_REPORT).write_text(json.dumps(report))
    return SimpleNamespace(root=tmp_path, manuscript_path=pdf)


def test_citation_verdicts_are_read_for_the_pdf_they_describe(tmp_path):
    # Arrange
    bundle = _bundle(tmp_path)
    # Act
    verdicts = read_citation_verification(bundle)
    # Assert
    assert verdicts == STATES


def test_citation_verdicts_are_dropped_once_the_pdf_changes(tmp_path):
    # Arrange
    bundle = _bundle(tmp_path)
    bundle.manuscript_path.write_bytes(b"recompiled manuscript")
    # Act
    verdicts = read_citation_verification(bundle)
    # Assert
    assert verdicts == {}


def test_citation_verdicts_are_never_read_through_a_symlink(tmp_path):
    # Arrange
    bundle = _bundle(tmp_path)
    path = tmp_path / CITATION_REPORT
    outside = tmp_path / "aliased.json"
    path.rename(outside)
    path.symlink_to(outside)
    # Act
    verdicts = read_citation_verification(bundle)
    # Assert
    assert verdicts == {}
