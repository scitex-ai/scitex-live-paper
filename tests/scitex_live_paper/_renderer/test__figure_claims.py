"""Tests for _renderer/_figure_claims.py: figure claims read as label + caption."""

from __future__ import annotations

from scitex_live_paper._renderer._figure_claims import (
    caption_before,
    figure_label,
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
