"""A scitex-writer manuscript's figures: which files, which numbers, where."""

from __future__ import annotations

from scitex_live_paper._renderer._writer_figures import (
    body_rank,
    caption_close_line,
    caption_dir,
    caption_label,
    is_figure_caption,
    number_figures,
    order_figures,
    placed_number,
)

DOC = "writer/01_manuscript/contents"
CAPTIONS = f"{DOC}/figures/caption_and_media"
CAPTION = r"""%% A comment: \caption{not this one}
\caption{\textbf{Two classifiers.}\\
\smallskip
\textbf{A}, Test images {grouped}.
}
\label{fig:01_overview}
"""


def test_only_main_caption_files_of_a_writer_document_are_figures():
    # Arrange
    paths = [
        f"{CAPTIONS}/01_overview.tex",
        f"{CAPTIONS}/01a_overview.tex",  # a panel: no caption of its own
        f"{CAPTIONS}/.01_hidden.tex",
        f"{CAPTIONS}/01_overview.png",
        f"{DOC}/results.tex",
        "paper/figures/caption_and_media/01_overview.tex",  # not under contents/
    ]
    # Act
    found = [is_figure_caption(p) for p in paths]
    # Assert
    assert found == [True, False, False, False, False, False]


def test_body_and_caption_files_share_their_documents_caption_directory():
    # Arrange
    files = [f"{DOC}/results.tex", f"{CAPTIONS}/02_loss.tex", "paper.tex"]
    # Act
    directories = [caption_dir(f) for f in files]
    # Assert
    assert directories == [CAPTIONS, CAPTIONS, None]


def test_body_files_sort_in_the_order_the_writer_inputs_them():
    # Arrange
    files = [f"{DOC}/results.tex", f"{DOC}/abstract.tex", f"{DOC}/introduction.tex"]
    # Act
    ordered = sorted(files, key=body_rank)
    # Assert
    assert ordered == [
        f"{DOC}/abstract.tex",
        f"{DOC}/introduction.tex",
        f"{DOC}/results.tex",
    ]


def test_unplaced_figures_are_numbered_in_file_name_order():
    # Arrange
    captions = [f"{CAPTIONS}/02_loss.tex", f"{CAPTIONS}/01_overview.tex"]
    # Act
    ordered = order_figures(captions, ["No placement here."])
    # Assert
    assert ordered == [f"{CAPTIONS}/01_overview.tex", f"{CAPTIONS}/02_loss.tex"]


def test_a_figure_the_body_places_is_numbered_first():
    # Arrange
    captions = [f"{CAPTIONS}/01_overview.tex", f"{CAPTIONS}/02_loss.tex"]
    bodies = ["% \\scitexfig{01} is commented out\nText.\n\\scitexfig{02}\n"]
    # Act
    ordered = order_figures(captions, bodies)
    # Assert
    assert ordered == [f"{CAPTIONS}/02_loss.tex", f"{CAPTIONS}/01_overview.tex"]


def test_each_writer_document_numbers_its_own_figures():
    # Arrange
    supplement = "writer/02_supplementary/contents/figures/caption_and_media"
    captions = [
        f"{CAPTIONS}/01_a.tex",
        f"{CAPTIONS}/02_b.tex",
        f"{supplement}/01_c.tex",
    ]
    bodies = {f"{DOC}/results.tex": "\\scitexfig{02}"}
    # Act
    numbers = number_figures(captions, bodies)
    # Assert
    assert numbers == {
        f"{CAPTIONS}/02_b.tex": 1,
        f"{CAPTIONS}/01_a.tex": 2,
        f"{supplement}/01_c.tex": 1,
    }


def test_caption_label_and_closing_brace_line_are_found():
    # Arrange
    text = CAPTION
    # Act
    found = (caption_label(text), caption_close_line(text))
    # Assert
    assert found == ("fig:01_overview", 4)


def test_only_a_line_holding_just_a_placement_places_a_figure():
    # Arrange
    lines = ["  \\scitexfig{01}  % here", "See \\scitexfig{02} inline.", "plain"]
    # Act
    found = [placed_number(line) for line in lines]
    # Assert
    assert found == ["01", None, None]
