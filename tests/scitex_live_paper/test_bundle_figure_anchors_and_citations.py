"""The bundle contract for figure frames and citation verdicts (no mocks).

A writer emits, beside the PDF, figure anchors (``figures`` + ``anchors`` with
``kind: "figure"``) and ``citation-verification.json``. These tests build real
bundle directories in ``tmp_path`` and check that:

* the loader frames a figure claim whose claim_id is the figure id, with no
  viewer change (anchors are keyed by claim_id);
* the shipped JSON Schemas accept the documented shapes, including the
  optional fields added within v1, and the pre-existing minimal shapes;
* ``validate`` reports sidecars a reader would ignore, and nothing for
  valid or absent ones.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner

from scitex_live_paper._cli import cli
from scitex_live_paper._cli.validate import _validate_bundle
from scitex_live_paper.bundle import load
from scitex_live_paper.evidence.citations import (
    CITATION_REPORT,
    CITATION_SCHEMA,
    citation_entries,
    citation_report_issues,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "bundle-min"
SCHEMAS = Path(__file__).resolve().parents[2] / "src" / "scitex_live_paper" / "evidence"
FIGURE_ID = "fig_3f2a9c1d"
BOX = {"page": 2, "bbox": [72.0, 400.0, 540.0, 700.0]}


def _bundle(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "bundle"
    root.mkdir()
    shutil.copyfile(FIXTURES / "manuscript.pdf", root / "manuscript.pdf")
    (root / "figz").mkdir()
    (root / "figz" / "accuracy.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    claims = [
        {
            "claim_id": FIGURE_ID,
            "file_path": "01_manuscript/contents/figures/caption_and_media/01_accuracy.tex",
            "claim_type": "figure",
            "claim_value": "\\ref{fig:01_accuracy}",
            "source_file": "scripts/out/accuracy.png",
            "source_session": "2026Y-12M-07D-10h00m00s_ab12",
            "status": "verified",
            "figure_id": "accuracy",
            "figure_path": "scripts/out/accuracy.png",
        }
    ]
    (root / "claims.json").write_text(
        json.dumps({"schema_version": "1.6", "claims": claims})
    )
    return root, hashlib.sha256((root / "manuscript.pdf").read_bytes()).hexdigest()


def _anchors(digest: str) -> dict:
    return {
        "schema": "scitex-writer.pdf-anchors/v1",
        "pdf": "manuscript.pdf",
        "pdf_sha256": digest,
        "anchors": {FIGURE_ID: {**BOX, "kind": "figure"}},
        "figures": {
            FIGURE_ID: {
                **BOX,
                "label": "fig:01_accuracy",
                "image": "01_manuscript/contents/figures/caption_and_media/jpg_for_compilation/01_accuracy.jpg",
                "source_image": "scripts/out/accuracy.png",
                "recipe": "scripts/out/accuracy.yaml",
                "figrecipe": True,
                "claim_id": FIGURE_ID,
            }
        },
    }


def _citations(digest: str, *, checked: bool = True) -> dict:
    if checked:
        citations = {
            "smith2020": {
                "status": "verified",
                "match": "doi",
                "doi": "10.1000/xyz",
                "link": "https://doi.org/10.1000/xyz",
                "resolver_source": "crossref",
            },
            "doe2019": {
                "status": "stub",
                "match": "not_found",
                "reason": "No matching record in any source.",
            },
        }
        checker = {
            "name": "scitex-scholar",
            "version": "1.29.8",
            "state": "checked",
            "offline": False,
        }
    else:
        citations = {
            key: {
                "status": "unknown",
                "match": "unchecked",
                "reason": "Not checked: scitex-scholar is not installed.",
            }
            for key in ("smith2020", "doe2019")
        }
        checker = {
            "name": "scitex-scholar",
            "state": "unchecked",
            "reason": "scitex-scholar is not installed",
        }
    return {
        "schema": CITATION_SCHEMA,
        "pdf_sha256": digest,
        "checked_at": "2026-12-07T10:00:00+00:00",
        "checker": checker,
        "citations": citations,
    }


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_figure_claim_is_framed_by_its_figure_anchor(tmp_path):
    # Arrange
    root, digest = _bundle(tmp_path)
    _write(root / "pdf-anchors.json", _anchors(digest))
    # Act
    claim = load(root).claims[0]
    # Assert
    assert (claim.extras["anchor"], claim.extras["figure_id"]) == (BOX, "accuracy")


@pytest.mark.parametrize(
    ("checked", "expected"), [(True, {"verified", "stub"}), (False, {"unknown"})]
)
def test_citation_verdicts_reach_the_viewer_payload(tmp_path, checked, expected):
    # Arrange
    root, digest = _bundle(tmp_path)
    report = _citations(digest, checked=checked)
    # Act
    entries = citation_entries(report["citations"])
    # Assert
    assert {key: entry["status"] in expected for key, entry in entries.items()} == {
        "smith2020": True,
        "doe2019": True,
    }


@pytest.mark.parametrize("checked", [True, False])
def test_documented_citation_reports_have_no_issues(checked):
    # Arrange
    report = _citations("c" * 64, checked=checked)
    # Act
    issues = citation_report_issues(report, "c" * 64)
    # Assert
    assert issues == []


def test_valid_sidecars_validate_clean(tmp_path):
    # Arrange
    root, digest = _bundle(tmp_path)
    _write(root / "pdf-anchors.json", _anchors(digest))
    _write(root / CITATION_REPORT, _citations(digest))
    # Act
    result = CliRunner().invoke(cli, ["validate", str(root)])
    # Assert
    assert result.exit_code == 0, result.output


def test_absent_sidecars_are_not_issues(tmp_path):
    # Arrange
    root, _digest = _bundle(tmp_path)
    # Act
    issues = _validate_bundle(load(root))
    # Assert
    assert issues == []


@pytest.mark.parametrize("name", ["pdf-anchors.json", CITATION_REPORT])
def test_stale_sidecar_is_reported(tmp_path, name):
    # Arrange
    root, _digest = _bundle(tmp_path)
    _write(root / "pdf-anchors.json", _anchors("0" * 64))
    _write(root / CITATION_REPORT, _citations("0" * 64))
    # Act
    issues = _validate_bundle(load(root))
    # Assert
    assert any(i.startswith(f"{name}: pdf_sha256") for i in issues)


def test_unchecked_report_with_a_verdict_is_reported():
    # Arrange
    report = _citations("a" * 64, checked=False)
    report["citations"]["smith2020"]["status"] = "verified"
    # Act
    issues = citation_report_issues(report, "a" * 64)
    # Assert
    assert issues == [
        "checker.state is 'unchecked' but a verdict other than 'unknown' is present"
    ]


def test_figure_without_matching_anchor_is_reported(tmp_path):
    # Arrange
    root, digest = _bundle(tmp_path)
    payload = _anchors(digest)
    payload["anchors"] = {}
    _write(root / "pdf-anchors.json", payload)
    # Act
    issues = _validate_bundle(load(root))
    # Assert
    assert issues == [
        f"pdf-anchors.json: figure {FIGURE_ID!r} has no matching entry in 'anchors'"
    ]


@pytest.mark.parametrize(
    ("schema", "payload"),
    [
        ("pdf-anchors.schema.json", _anchors("b" * 64)),
        ("pdf-anchors.schema.json", {"pdf_sha256": "b" * 64, "anchors": {"c1": BOX}}),
        ("citation-verification.schema.json", _citations("b" * 64)),
        ("citation-verification.schema.json", _citations("b" * 64, checked=False)),
        (
            "citation-verification.schema.json",
            {
                "schema": CITATION_SCHEMA,
                "pdf_sha256": "b" * 64,
                "citations": {"k": {"status": "verified"}},
            },
        ),
        (
            # A reference no source lists, checked by hand (the bib entry's
            # manually_verified note): verified, match "manual".
            "citation-verification.schema.json",
            {
                "schema": CITATION_SCHEMA,
                "pdf_sha256": "b" * 64,
                "citations": {
                    "romano2006": {
                        "status": "verified",
                        "match": "manual",
                        "reason": "Verified by hand: proceedings paper, no DOI.",
                    }
                },
            },
        ),
    ],
)
def test_shipped_schemas_accept_the_documented_shapes(schema, payload):
    # Arrange
    jsonschema = pytest.importorskip("jsonschema")
    document = json.loads((SCHEMAS / schema).read_text(encoding="utf-8"))
    # Act
    errors = list(jsonschema.Draft202012Validator(document).iter_errors(payload))
    # Assert
    assert errors == []
