"""Which registered claims stand in this version of the paper (real files, no mocks).

Every way a paper places a claim is read: a number (``\\vclaim``), a sentence
(``\\sclaim``), a figure, a table, the supplement, a position the claim record
itself carries, and a LaTeX manuscript. A claim the author removed is known to be
gone, and what cannot be told is told as such.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._coverage._in_text import marks_in_tex

PLACE = {"page": 1, "bbox": [100, 100, 120, 112]}
MAIN = ".scitex/writer/01_manuscript"
SUPPLEMENT = ".scitex/writer/02_supplementary"


def _claim(claim_id="n", kind="value", value="7.9", folder=MAIN, **more):
    return {
        "claim_id": claim_id,
        "claim_type": kind,
        "claim_value": value,
        "file_path": f"{folder}/contents/abstract.tex",
        "line_number": 6,
        "status": "verified",
        **more,
    }


class Paper:
    """A project with a bundle, its PDFs, their anchors files, and compiled LaTeX."""

    def __init__(self, project: Path):
        self.project = project
        self.bundle = project / ".scitex/live_paper/bundle"
        self.bundle.mkdir(parents=True)

    def pdf(self, name="manuscript", anchors=None, **sidecar):
        data = f"%PDF-1.4 {name}".encode()
        (self.bundle / f"{name}.pdf").write_bytes(data)
        if anchors is not None:
            payload = {
                "schema": "scitex-writer.pdf-anchors/v1",
                "pdf_sha256": hashlib.sha256(data).hexdigest(),
                "anchors": anchors,
                "noclaim": [PLACE],
                **sidecar,
            }
            path = self.bundle / f"{name}.pdf-anchors.json"
            path.write_text(json.dumps(payload))

    def tex(self, folder, name, body):
        path = self.project / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\\begin{document}\n" + body + "\n\\end{document}\n")

    def in_text(self, claim, *, project=False):
        (self.bundle / "claims.json").write_text(json.dumps({"claims": [claim]}))
        inside = self.project if project else None
        return bundle_module.load(self.bundle, inside=inside).claims[0].in_text


@pytest.fixture
def paper(tmp_path):
    return Paper(tmp_path / "project")


@pytest.mark.parametrize(
    "claim",
    [
        _claim("n", "value"),
        _claim("n", "statistic", "p = 0.03"),
        _claim("n", "text", "Leaves grew longer in shade."),
        _claim("n", "figure", "\\ref{fig:leaf}"),
    ],
    ids=["value", "statistic", "sentence", "figure"],
)
def test_a_claim_with_a_place_in_the_pdf_is_in_the_text(paper, claim):
    # Arrange
    paper.pdf(anchors={"n": PLACE})
    # Act
    found = paper.in_text(claim)
    # Assert
    assert found is True


def test_a_claim_printed_only_in_the_supplement_is_in_the_text(paper):
    # Arrange
    paper.pdf(anchors={})
    paper.pdf("supplementary", anchors={"n": PLACE})
    # Act
    found = paper.in_text(_claim(folder=SUPPLEMENT))
    # Assert
    assert found is True


def test_a_place_in_the_claim_record_itself_is_enough(paper):
    # Arrange
    paper.pdf()
    # Act
    found = paper.in_text(_claim(anchor=PLACE))
    # Assert
    assert found is True


def test_a_number_whose_mark_the_author_removed_is_gone(paper):
    # Arrange: the compile recorded positions, but none for this number.
    paper.pdf(anchors={})
    # Act
    found = paper.in_text(_claim())
    # Assert
    assert found is False


def test_a_number_missing_from_both_pdfs_is_gone(paper):
    # Arrange
    paper.pdf(anchors={})
    paper.pdf("supplementary", anchors={"other": PLACE})
    # Act
    found = paper.in_text(_claim(folder=SUPPLEMENT))
    # Assert
    assert found is False


def test_a_table_is_found_by_its_label_in_the_compiled_text(paper):
    # Arrange: the anchors file lists no tables.
    paper.pdf(anchors={"other": PLACE})
    paper.tex(MAIN, "manuscript.tex", "\\caption{Leaves}\\label{tab:leaf}")
    # Act
    found = paper.in_text(_claim("t1", "table", "\\ref{tab:leaf}"), project=True)
    # Assert
    assert found is True


def test_a_table_the_author_removed_is_gone(paper):
    # Arrange
    paper.pdf(anchors={"other": PLACE})
    paper.tex(MAIN, "manuscript.tex", "No table here.")
    # Act
    found = paper.in_text(_claim("t1", "table", "\\ref{tab:leaf}"), project=True)
    # Assert
    assert found is False


@pytest.mark.parametrize("kind", ["table", "figure", "text"])
def test_a_kind_the_anchors_file_may_leave_out_is_unknown_without_the_text(paper, kind):
    # Arrange
    paper.pdf(anchors={"other": PLACE})
    # Act
    found = paper.in_text(_claim("t1", kind, "\\ref{tab:leaf}"))
    # Assert
    assert found is None


def test_a_claim_of_a_supplement_that_is_not_here_is_unknown(paper):
    # Arrange: the bundle carries the main text alone.
    paper.pdf(anchors={"other": PLACE})
    # Act
    found = paper.in_text(_claim(folder=SUPPLEMENT))
    # Assert
    assert found is None


def test_a_claim_of_a_supplement_that_is_not_here_is_read_from_its_text(paper):
    # Arrange
    paper.pdf(anchors={"other": PLACE})
    paper.tex(SUPPLEMENT, "supplementary.tex", "It was \\vclaim{n} mm.")
    # Act
    found = paper.in_text(_claim(folder=SUPPLEMENT), project=True)
    # Assert
    assert found is True


@pytest.mark.parametrize(
    "sidecar",
    [
        None,
        {"anchors": {}, "noclaim": []},
        {"anchors": {"other": PLACE}, "schema": "another-tool/v1"},
        {"anchors": {"other": PLACE}, "pdf_sha256": "0" * 64},
    ],
    ids=["absent", "records nothing", "another tool", "another pdf"],
)
def test_without_a_record_of_the_printed_numbers_it_is_unknown(paper, sidecar):
    # Arrange
    paper.pdf(**(sidecar or {}))
    # Act
    found = paper.in_text(_claim())
    # Assert
    assert found is None


def test_a_compiled_text_behind_a_link_is_not_read(paper, tmp_path):
    # Arrange
    paper.pdf()
    elsewhere = tmp_path / "elsewhere.tex"
    elsewhere.write_text("\\vclaim{n}")
    (paper.project / MAIN).mkdir(parents=True)
    (paper.project / MAIN / "manuscript.tex").symlink_to(elsewhere)
    # Act
    found = paper.in_text(_claim(), project=True)
    # Assert
    assert found is None


def test_a_latex_manuscript_shows_the_claims_it_marks(paper):
    # Arrange
    (paper.bundle / "manuscript.tex").write_text("It was \\vclaim[nature]{n} mm.")
    # Act
    found = paper.in_text(_claim())
    # Assert
    assert found is True


def test_a_latex_manuscript_without_the_mark_leaves_it_unknown(paper):
    # Arrange: such a paper may place claims by file and line only.
    (paper.bundle / "manuscript.tex").write_text("It was 7.9 mm.")
    # Act
    found = paper.in_text(_claim())
    # Assert
    assert found is None


def test_only_printed_marks_and_labels_count():
    # Arrange: a package, a comment, pointers, and four real marks.
    tex = (
        "\\usepackage{pkg}\\newcommand{\\n}{\\vclaim{macro}}\\begin{document}\n"
        "% \\vclaim{commented}\n"
        "See \\ref{tab:pointed}, \\cite{smith}. 5\\% of \\vclaim{a} and\n"
        "\\sclaim{s}{a, cite:smith}{Longer.} \\label{tab:real}\n"
    )
    # Act
    marks = marks_in_tex(tex)
    # Assert
    assert marks == {"macro", "a", "s", "tab:real"}
