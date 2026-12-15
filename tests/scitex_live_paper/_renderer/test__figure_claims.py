"""Tests for _renderer/_figure_claims.py: figure claims read as label + caption."""

from __future__ import annotations

from scitex_live_paper._renderer._figure_claims import (
    caption_before,
    figure_label,
    figure_name,
    figure_texts,
    plain_caption,
)

#: A scitex-writer caption file: the claim is located at its \label line (11).
WRITER_CAPTION = r"""%% Caption of Figure 1. The image overview.png is linked here.
%% A comment with a {brace} and \caption{not this} is ignored.
\caption{\textbf{Two classifiers on handwritten digits.}\\
\smallskip
\textbf{A}, The first test image of each class.
\textbf{B}, Confusion matrix (white, 0; dark blue, 1).
\textbf{C}, Per-class recall of both classifiers
with $\{x\}$ braces escaped.
}

\label{fig:overview}
"""


def test_figure_label_comes_from_the_stated_reference():
    # Arrange
    stated = [
        r"\ref{fig:01_overview}",
        r" \autoref{ fig:a } ",
        "Fig 1 shows p<0.05",
        None,
    ]
    # Act
    labels = [figure_label(value) for value in stated]
    # Assert
    assert labels == ["fig:01_overview", "fig:a", None, None]


def test_writer_caption_reads_as_plain_text():
    # Arrange
    line = 11
    # Act
    caption = caption_before(WRITER_CAPTION, line)
    # Assert
    assert caption == (
        "Two classifiers on handwritten digits. A, The first test image of each class. "
        "B, Confusion matrix (white, 0; dark blue, 1). C, Per-class recall of both "
        "classifiers with {x} braces escaped."
    )


def test_caption_after_the_claim_line_is_not_used():
    # Arrange
    line = 2
    # Act
    caption = caption_before(WRITER_CAPTION, line)
    # Assert
    assert caption is None


def test_unclosed_caption_is_left_out():
    # Arrange
    tex = "\\caption{never closed\n\\label{fig:x}\n"
    # Act
    caption = caption_before(tex, 2)
    # Assert
    assert caption is None


def test_long_caption_ends_with_an_ellipsis():
    # Arrange
    tex = "word " * 400
    # Act
    caption = plain_caption(tex)
    # Assert
    assert (len(caption), caption[-1]) == (600, "…")


def _figure_entry(
    claim_id, label, file="doc/contents/figures/caption_and_media/01_a.tex"
):
    return {
        "claim_id": claim_id,
        "claim_type": "figure",
        "stated_text": rf"\ref{{{label}}}",
        "stated_value": rf"\ref{{{label}}}",
        "location": {"file": file, "line": 11},
    }


def test_figure_claim_is_named_as_the_text_numbers_it():
    """A figure claim's panel title read `\\ref{fig:...}`; it reads as the
    name the manuscript's references give the figure, with its caption."""
    # Arrange
    entry = _figure_entry("fig:overview", "fig:overview")
    labels = {"fig:overview": "Figure 2"}
    texts = {entry["location"]["file"]: WRITER_CAPTION}
    # Act
    figures = figure_texts([entry], labels, texts)
    # Assert
    assert figures == {
        "fig:overview": {
            "label": "fig:overview",
            "name": "Figure 2",
            "number": 2,
            "caption": caption_before(WRITER_CAPTION, 11),
        }
    }


def test_figure_claim_without_its_text_reads_as_a_readable_label():
    # Arrange: no manuscript text (a bundle-only render), and a non-figure claim
    entries = [
        _figure_entry("c1", "fig:two_runs-compared"),
        {"claim_id": "v", "claim_type": "value", "stated_value": "0.9"},
    ]
    # Act
    figures = figure_texts(entries)
    # Assert
    assert figures == {
        "c1": {"label": "fig:two_runs-compared", "name": "Figure (two runs compared)"}
    }


def test_figure_names_never_show_tex():
    # Arrange
    cases = [("fig:a_b", 3), ("fig:a_b", None), ("figure-x", None), ("fig:", None)]
    # Act
    names = [figure_name(label, number) for label, number in cases]
    # Assert
    assert names == ["Figure 3", "Figure (a b)", "Figure (x)", "Figure"]
