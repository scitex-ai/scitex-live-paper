"""Shipped figures become clickable thumbnails; figure references read "Figure N"."""

from __future__ import annotations

import base64

from markupsafe import escape
from scitex_live_paper._renderer._figures import figure_entries
from scitex_live_paper._renderer._latex_inline import collect_labels, render_inline
from scitex_live_paper._renderer._paper_presentation import presentation_lines
from scitex_live_paper._renderer.paper import highlight_lines

FIGURES_TEX = "\n".join(
    [
        r"\section{Results}\label{sec:results}",
        r"\begin{figure}",
        r"\includegraphics[width=\linewidth]{figures/accuracy.png}",
        r"\caption{Accuracy}\label{fig:accuracy}",
        r"\end{figure}",
        r"\begin{table}\label{tab:runs}\end{table}",
        r"\begin{figure*}",
        r"\label{fig:loss}",
        r"\end{figure*}",
    ]
)


def _read(contents):
    return lambda name: contents.get(name)


def test_figure_labels_are_numbered_in_order_of_appearance():
    # Arrange
    # Act
    labels = collect_labels([FIGURES_TEX])
    # Assert
    assert labels == {
        "sec:results": "Results",
        "fig:accuracy": "Figure 1",
        "tab:runs": "Table 1",
        "fig:loss": "Figure 2",
    }


def test_figure_numbering_continues_across_files():
    # Arrange
    second = "\\begin{figure}\\label{fig:third}\\end{figure}"
    # Act
    labels = collect_labels([FIGURES_TEX, second])
    # Assert
    assert labels["fig:third"] == "Figure 3"


def test_a_figure_reference_links_to_its_figure_as_figure_n():
    # Arrange
    labels = collect_labels([FIGURES_TEX])
    # Act
    html = render_inline(str(escape(r"See \ref{fig:loss}.")), labels)
    # Assert
    assert '<a class="lp-tex-ref" href="#lp-label-fig:loss">Figure 2</a>' in html


def test_figure_entries_prefer_svg_and_skip_other_files():
    # Arrange
    contents = {
        "plot.svg": b"<svg/>",
        "plot.png": b"png",
        "notes.txt": b"x",
        "only.png": b"p",
    }
    # Act
    figures = figure_entries(sorted(contents), _read(contents))
    # Assert
    assert figures == {
        "only": {
            "id": "only",
            "src": "data:image/png;base64," + base64.b64encode(b"p").decode(),
        },
        "plot": {
            "id": "plot",
            "src": "data:image/svg+xml;base64," + base64.b64encode(b"<svg/>").decode(),
        },
    }


def test_figure_entries_omit_figures_that_cannot_be_read():
    # Arrange
    contents = {"large.png": None}
    # Act
    figures = figure_entries(["large.png"], _read(contents))
    # Assert
    assert figures == {}


def test_includegraphics_of_a_shipped_figure_becomes_a_thumbnail():
    # Arrange
    figure = {"id": "accuracy", "src": "data:image/png;base64,cA=="}
    # Act
    rows = presentation_lines(
        FIGURES_TEX, highlight_lines(FIGURES_TEX, []), figures={"accuracy": figure}
    )
    # Assert
    assert (rows[2]["figure"], rows[2]["figure_note"]) == (figure, False)


def test_includegraphics_of_an_unshipped_figure_keeps_the_note():
    # Arrange
    # Act
    rows = presentation_lines(FIGURES_TEX, highlight_lines(FIGURES_TEX, []), figures={})
    # Assert
    assert (rows[2]["figure"], rows[2]["figure_note"]) == (None, True)


def test_figure_entries_embed_a_jpeg_figure_as_image_jpeg():
    # Arrange
    names = ["fig_photo.jpg"]
    # Act
    entries = figure_entries(names, lambda name: b"\xff\xd8\xff")
    # Assert
    assert entries["fig_photo"]["src"].startswith("data:image/jpeg;base64,")
