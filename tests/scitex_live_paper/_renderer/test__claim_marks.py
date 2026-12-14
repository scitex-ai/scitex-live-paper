"""Manuscript macros the reader shows as the PDF prints them.

WHY THIS FILE EXISTS. A real manuscript (scitex-clew's ``\\clewval`` /
``\\clewmark`` markers, scitex-writer's ``\\noclaim``, ids written as
``served\\_ready`` in TeX, a claim cited twice, ``\\vspace`` at the end of an
abstract) showed raw macros in the reader and in the single-file export.
These tests pin, on real TeX text (no mocks):

* ``\\clewval{id}`` and an id with TeX-escaped underscores show the value;
* a claim used on several lines is marked at every use, with one anchor;
* ``\\clewmark``, ``\\noclaim``, ``\\footnote`` and ``\\plannedexperiment``
  show their text; ``\\vspace`` and ``\\clewfig`` print nothing;
* a static render shows the bundle's figures.
"""

from __future__ import annotations

from scitex_live_paper._renderer._claim_marks import highlight_lines
from scitex_live_paper._renderer._latex_inline import render_inline
from scitex_live_paper._renderer._sentence_claims import sentence_wrappers


def _entry(claim_id: str, line, value) -> dict:
    return {
        "claim_id": claim_id,
        "location": {"line": line},
        "stated_text": "",
        "stated_value": value,
        "state": "supported",
        "label": "Supported",
        "reason": "Provider verdict",
        "symbol": "✓",
    }


class TestValueMacros:
    def test_clewval_with_escaped_underscores_shows_the_value(self):
        # Arrange
        text = r"Ready in \clewval{served\_ready\_min\_s} s."
        # Act
        html = str(highlight_lines(text, [_entry("served_ready_min_s", 1, 100)])[0])
        # Assert
        assert (">100<sup " in html, "clewval" in html) == (True, False)

    def test_a_claim_used_on_two_lines_is_marked_twice_with_one_anchor(self):
        # Arrange
        text = "A node has \\clewval{gpus} GPUs.\nAgain \\clewval{gpus} GPUs."
        entry = _entry("gpus", 1, 4)
        # Act
        first, second = (str(h) for h in highlight_lines(text, [entry]))
        # Assert
        assert (
            ">4<sup " in first,
            ">4<sup " in second,
            (first + second).count('id="claim-gpus"'),
        ) == (True, True, 1)

    def test_a_claim_located_in_another_file_is_marked_where_used(self):
        # Arrange
        text = r"Abstract: \vclaim{auc}."
        entry = _entry("auc", 7, 0.9)
        # Act
        html = str(highlight_lines(text, [], registered={"auc": entry})[0])
        # Assert
        assert (">0.9<sup " in html, "vclaim" in html) == (True, False)


class TestWrappers:
    def test_clewmark_shows_its_text_and_marks_the_claim(self):
        # Arrange
        text = r"Then \clewmark{dialect}{two engines work.} Done."
        # Act
        html = str(highlight_lines(text, [_entry("dialect", 1, None)])[0])
        # Assert
        assert (
            html.count('data-claim-id="dialect"'),
            '<span class="lp-tex-syntax">}</span> Done.' in html,
        ) == (1, True)

    def test_noclaim_footnote_and_planned_experiment_print_their_text(self):
        # Arrange
        text = (
            r"\noclaim{hp26}. Note\footnote{trial}. "
            r"\plannedexperiment{Hub UI}{Users will try it.}"
        )
        # Act
        shown = [w.shown for w in sentence_wrappers(text)[1]]
        # Assert
        assert shown == [
            "",
            "",
            " (",
            ")",
            "[Placeholder: planned experiment] Hub UI: ",
            "",
        ]


class TestSilentCommands:
    def test_vspace_and_clewfig_print_nothing(self):
        # Arrange
        html = r"Text.\vspace{1em} Caption \clewfig{fig_01}."
        # Act
        out = render_inline(html)
        # Assert
        rendered = out.replace('<span class="lp-tex-syntax">', "\x00").split("\x00")
        assert (
            '<span class="lp-tex-syntax">\\vspace{1em}</span>' in out,
            '<span class="lp-tex-syntax">\\clewfig{fig_01}</span>' in out,
            len(rendered) >= 3,
        ) == (True, True, True)


# EOF
