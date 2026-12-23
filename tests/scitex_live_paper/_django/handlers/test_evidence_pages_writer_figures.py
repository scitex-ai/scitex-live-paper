"""A scitex-writer manuscript's figures appear in the HTML manuscript.

The writer keeps each figure's caption (``\\caption`` + ``\\label``) in
``contents/figures/caption_and_media/NN_<name>.tex``; the body never holds the
float. The HTML manuscript shows each figure (thumbnail, "Figure N." and its
caption) where the body places it (``\\scitexfig{NN}``) or in a Figures
section after the text, numbered as LaTeX numbers them, and ``\\ref`` to its
label links to it. Served through the real mount and the rooted reader.
"""

from __future__ import annotations

import re

from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture

DOC = "writer/01_manuscript/contents"
CAPTIONS = f"{DOC}/figures/caption_and_media"
RESULTS = (
    "\\section{Results}\n"
    "Accuracy was \\vclaim{value} (Figure~\\ref{fig:02_loss}; \\ref{fig:01_overview}).\n"
    "\\scitexfig{02}\n"
)


def _prepare(host):
    root = host.roots["alice"]
    (root / CAPTIONS).mkdir(parents=True)
    (root / DOC / "results.tex").write_text(RESULTS)
    (root / CAPTIONS / "01_overview.tex").write_text(
        "%% Edit this caption.\n"
        "\\caption{\\textbf{Overview.}\\\\\n"
        "A, the test images.\n"
        "}\n"
        "\\label{fig:01_overview}\n"
    )
    (root / CAPTIONS / "02_loss.tex").write_text(
        "\\caption{\\textbf{Loss.}}\n\\label{fig:02_loss}\n"
    )
    (root / CAPTIONS / "01a_overview.tex").write_text(
        "\\caption{A panel: not a figure.}\n"
    )
    (root / "figz").mkdir(exist_ok=True)
    (root / "figz" / "01_overview.svg").write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='20'/>"
    )
    host.reports["alice"]["claims"][0]["location"] = {
        "file": f"{DOC}/results.tex",
        "line": 2,
    }


def _section(html, anchor):
    found = re.search(
        r'<section class="lp-paper-section lp-paper-figure" id="'
        + anchor
        + r'">.*?</section>',
        html,
        re.DOTALL,
    )
    return found.group(0) if found else None


def test_writer_figures_are_numbered_placed_and_referenced(evidence_host):
    # Arrange
    _prepare(evidence_host)
    # Act
    html = get(evidence_host, inline="1").content.decode()
    results = html[html.index(f'data-file="{DOC}/results.tex"') :]
    figures = html[html.index('class="lp-paper-figures-heading"') :]
    loss = _section(html, "lp-writer-figure-02_loss")
    overview = _section(html, "lp-writer-figure-01_overview")
    # Assert: 02 is placed in the results (Figure 1); 01 collects at the end (Figure 2)
    assert (
        loss is not None and loss in results and loss not in figures,
        overview is not None and overview in figures,
        '<strong class="lp-figure-name">Figure 1.</strong>' in loss,
        '<strong class="lp-figure-name">Figure 2.</strong>' in overview,
        'data-figure-id="01_overview"' in overview,
        "lp-tex-figure-note" in loss,
        '<a class="lp-tex-ref" href="#lp-writer-figure-02_loss">1</a>' in results,
        '<a class="lp-tex-ref" href="#lp-writer-figure-01_overview">Figure 2</a>'
        in results,
        "01a_overview" not in html,
        '<span class="lp-paper-line lp-tex-source-only">}</span>' in overview,
    ) == (True,) * 10


def test_unreadable_caption_directory_leaves_the_text_readable(evidence_host):
    # Arrange: the caption directory is a symbolic link the reader will not follow
    root = evidence_host.roots["alice"]
    (root / DOC).mkdir(parents=True)
    (root / DOC / "results.tex").write_text(RESULTS)
    (root / "elsewhere").mkdir()
    (root / "elsewhere" / "01_overview.tex").write_text(
        "\\caption{x}\\label{fig:01_overview}\n"
    )
    (root / DOC / "figures").mkdir()
    (root / DOC / "figures" / "caption_and_media").symlink_to(root / "elsewhere")
    evidence_host.reports["alice"]["claims"][0]["location"] = {
        "file": f"{DOC}/results.tex",
        "line": 2,
    }
    # Act
    response = get(evidence_host, inline="1")
    html = response.content.decode()
    # Assert
    assert (
        response.status_code,
        "lp-paper-figures-heading" in html,
        "Accuracy was" in html,
    ) == (
        200,
        False,
        True,
    )


def test_a_figure_shipped_under_its_source_name_is_shown(evidence_host):
    # Arrange: clew ships a figure claim's source file; the caption is named otherwise.
    _prepare(evidence_host)
    root = evidence_host.roots["alice"]
    (root / "figz" / "loss_plot.svg").write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='20'/>"
    )
    claims = evidence_host.reports["alice"]["claims"]
    claims.append(
        {
            **claims[0],
            "claim_id": "fig:02_loss",
            "claim_type": "figure",
            "location": {"file": f"{CAPTIONS}/02_loss.tex", "line": 2},
            "source": {"file": "scripts/plot_out/loss_plot.svg", "locator": None},
        }
    )
    # Act
    html = get(evidence_host, inline="1").content.decode()
    # Assert
    assert 'data-figure-id="loss_plot"' in _section(html, "lp-writer-figure-02_loss")


def test_the_view_inside_a_japanese_reader_is_in_japanese(evidence_host):
    # Arrange
    _prepare(evidence_host)
    # Act
    html = evidence_host.client.get(
        "/mounted/paper/paper.html",
        {"project": "alice", "inline": "1"},
        headers={"accept-language": "ja"},
    ).content.decode()
    # Assert
    assert (
        '<html lang="ja">' in html,
        "LaTeX の原文を表示" in html,
        "Show LaTeX source" in html,
        "is not shipped" in html,
    ) == (True, True, False, False)
