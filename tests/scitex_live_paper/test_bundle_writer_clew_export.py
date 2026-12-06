"""STX-TQ tests: a bundle assembled from a real scitex-writer + scitex-clew
project (found dog-fooding a writer-built paper).

Each test pins one defect seen on that paper:

1. clew's ``export_claims_json`` writes ``schema_version`` (not ``schema``);
   the loader dropped it, so the landing page showed no schema.
2. scitex-writer writes ``<manuscript>.pdf-anchors.json`` beside the PDF
   (the documented anchor contract); the loader ignored it, so no claim of a
   writer-built paper had an overlay. (The reader's own checks are tested in
   ``test__pdf_anchors.py``.)
3. writer claims keep the bare number in ``claim_value`` (``"7"``) and its
   meaning in ``metadata``; the sidebar listed bare numbers.
4. ``source_file`` is the data file a value was read from; the claims page
   labelled it "Producing script" and never showed the script recorded in
   ``provenance.yaml``.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import yaml
from scitex_live_paper._renderer.claims import render_claims_sidebar
from scitex_live_paper._renderer.viewer import render_viewer
from scitex_live_paper.bundle import load

FIXTURES = Path(__file__).resolve().parent / "fixtures"
PDF = FIXTURES / "bundle-min" / "manuscript.pdf"

WRITER_CLAIM = {
    "claim_id": "jobs_gpu",
    "file_path": ".scitex/writer/01_manuscript/contents/results.tex",
    "line_number": 12,
    "claim_type": "value",
    "claim_value": "7",
    "source_session": "2026Y-12M-06D-21h05m31s_riKw",
    "source_file": "scripts/analysis/05_summarize_job_ledger_out/job_counts.json",
    "source_hash": "62ad70fb",
    "status": "registered",
    "metadata": {
        "schema": "scitex-writer-claim/2",
        "type": "value",
        "value": {"value": 7, "display": "7", "unit": "jobs", "template": "{display}"},
        "context": "Submissions to GPU resource types",
    },
}
ANCHOR = {"page": 2, "bbox": [100.0, 200.0, 110.0, 212.0]}


def make_bundle(tmp_path, *, anchors_sha=None, inline_anchor=None):
    """A bundle shaped like `make live-paper` output of a writer project."""
    root = tmp_path / "bundle"
    root.mkdir()
    shutil.copyfile(PDF, root / "manuscript.pdf")
    claim = dict(WRITER_CLAIM)
    if inline_anchor is not None:
        claim["anchor"] = inline_anchor
    (root / "claims.json").write_text(
        json.dumps({"schema_version": "1.5", "claims": [claim]}), encoding="utf-8"
    )
    digest = anchors_sha or hashlib.sha256(PDF.read_bytes()).hexdigest()
    (root / "manuscript.pdf-anchors.json").write_text(
        json.dumps(
            {
                "schema": "scitex-writer.pdf-anchors/v1",
                "pdf": "manuscript.pdf",
                "pdf_sha256": digest,
                "anchors": {"jobs_gpu": dict(ANCHOR, rects=[ANCHOR])},
            }
        ),
        encoding="utf-8",
    )
    (root / "provenance.yaml").write_text(
        yaml.safe_dump(
            {
                "sessions": {
                    WRITER_CLAIM["source_session"]: {
                        "script": "scripts/analysis/05_summarize_job_ledger.py"
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    return root


def test_schema_version_from_clew_export_is_carried(tmp_path):
    # Arrange
    root = make_bundle(tmp_path)
    # Act
    loaded = load(root)
    # Assert
    assert loaded.schema_version == "1.5"


def test_numeric_schema_version_is_carried_as_string(tmp_path):
    # Arrange
    root = make_bundle(tmp_path)
    (root / "claims.json").write_text(
        json.dumps({"schema_version": 1.5, "claims": [WRITER_CLAIM]}), encoding="utf-8"
    )
    # Act
    loaded = load(root)
    # Assert
    assert loaded.schema_version == "1.5"


def test_writer_pdf_anchors_give_claim_an_anchor(tmp_path):
    # Arrange
    root = make_bundle(tmp_path)
    # Act
    loaded = load(root)
    # Assert
    assert loaded.claims[0].extras["anchor"] == ANCHOR


def test_stale_pdf_anchors_are_ignored(tmp_path):
    # Arrange
    root = make_bundle(tmp_path, anchors_sha="0" * 64)
    # Act
    loaded = load(root)
    # Assert
    assert "anchor" not in loaded.claims[0].extras and loaded.pdf_anchors_path is None


def test_pdf_bound_anchor_replaces_inline_claim_anchor(tmp_path):
    # Arrange
    inline = {"page": 1, "bbox": [1.0, 2.0, 3.0, 4.0]}
    root = make_bundle(tmp_path, inline_anchor=inline)
    # Act
    loaded = load(root)
    # Assert
    assert loaded.claims[0].extras["anchor"] == ANCHOR


def test_writer_claim_label_says_what_the_number_is(tmp_path):
    # Arrange
    root = make_bundle(tmp_path)
    # Act
    label = load(root).claims[0].label
    # Assert
    assert label == "Submissions to GPU resource types: 7 jobs"


def test_claim_without_metadata_labels_with_claim_value(tmp_path):
    # Arrange
    root = make_bundle(tmp_path)
    plain = {k: v for k, v in WRITER_CLAIM.items() if k != "metadata"}
    (root / "claims.json").write_text(json.dumps([plain]), encoding="utf-8")
    # Act
    label = load(root).claims[0].label
    # Assert
    assert label == "7"


def test_producing_script_comes_from_provenance_session(tmp_path):
    # Arrange
    loaded = load(make_bundle(tmp_path))
    # Act
    script = loaded.producing_script(loaded.claims[0])
    # Assert
    assert script == "scripts/analysis/05_summarize_job_ledger.py"


def test_claims_page_separates_source_file_and_producing_script(tmp_path):
    # Arrange
    loaded = load(make_bundle(tmp_path))
    # Act
    html = render_claims_sidebar(loaded, tmp_path / "site").claims_html.read_text()
    # Assert
    assert (
        "<dt>Source file</dt><dd><code>scripts/analysis/05_summarize_job_ledger_out/job_counts.json</code>"
        in html
        and "<dt>Producing script</dt><dd><code>scripts/analysis/05_summarize_job_ledger.py</code>"
        in html
    )


def test_claims_page_row_shows_the_label(tmp_path):
    # Arrange
    loaded = load(make_bundle(tmp_path))
    # Act
    html = render_claims_sidebar(loaded, tmp_path / "site").claims_html.read_text()
    # Assert
    assert "Submissions to GPU resource types: 7 jobs" in html


def test_static_viewer_receives_pdf_anchors(tmp_path):
    # Arrange
    loaded = load(make_bundle(tmp_path))
    # Act
    render_viewer(loaded, tmp_path / "site")
    # Assert
    assert json.loads((tmp_path / "site" / "claim-anchors.json").read_text()) == {
        "jobs_gpu": ANCHOR
    }
