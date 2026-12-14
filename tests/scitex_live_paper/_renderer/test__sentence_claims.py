"""The reader shows a sentence claim's SENTENCE, not its ``\\sclaim`` wrapper.

WHY THIS FILE EXISTS. scitex-writer's ``\\sclaim{id}{supports}{sentence}``
prints only the sentence, but the reader showed the macro verbatim
(``\\sclaim{s_abstract_e1}{fig:e1_capture}{Against ...}``) in the middle of
the abstract. These tests pin, on real TeX text (no mocks):

* the opening and the closing brace are found by brace matching, also when
  the sentence holds other claims or runs over lines;
* the paper renderer turns both into source-only syntax, keeps the marks of
  the claims inside, and marks a registered sentence claim at its opening;
* a malformed (never closed) sentence stays literal.
"""

from __future__ import annotations

from scitex_live_paper._renderer._sentence_claims import sentence_wrappers
from scitex_live_paper._renderer.paper import highlight_lines

_ONE_LINE = r"Before. \sclaim{s1}{auc}{The AUC was \vclaim{auc}.} After."
_TWO_LINES = (
    "\\sclaim{s2}{fig:a,cite:k}{Recall was\n\\vclaim{recall} {\\em high}.} Next."
)


def _entry(claim_id: str, line: int, value=None) -> dict:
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


class TestSentenceWrappers:
    def test_opening_and_closing_on_one_line(self):
        # Arrange
        # Act
        found = sentence_wrappers(_ONE_LINE)
        # Assert
        assert [(w.start, w.end, w.claim_id) for w in found[1]] == [
            (8, 8 + len(r"\sclaim{s1}{auc}{"), "s1"),
            (_ONE_LINE.rindex("}"), _ONE_LINE.rindex("}") + 1, None),
        ]

    def test_sentence_over_two_lines_with_nested_braces(self):
        # Arrange
        # Act
        found = sentence_wrappers(_TWO_LINES)
        # Assert
        assert (
            [(w.start, w.claim_id) for w in found[1]],
            [(w.start, w.claim_id) for w in found[2]],
        ) == ([(0, "s2")], [(_TWO_LINES.split("\n")[1].index(".}") + 1, None)])

    def test_unclosed_sentence_is_left_alone(self):
        # Arrange
        # Act
        found = sentence_wrappers(r"\sclaim{s3}{x}{never closed")
        # Assert
        assert found == {}


class TestReaderShowsTheSentence:
    def test_wrapper_becomes_syntax_and_inner_claim_keeps_its_mark(self):
        # Arrange
        entries = [_entry("auc", 1, 0.88)]
        # Act
        html = str(highlight_lines(_ONE_LINE, entries)[0])
        # Assert
        assert (
            '<span class="lp-tex-syntax">\\sclaim{s1}{auc}{</span>' in html,
            '.<span class="lp-tex-syntax">}</span> After.' in html,
            'data-claim-id="auc"' in html,
            ">0.88<sup " in html,
        ) == (True, True, True, True)

    def test_registered_sentence_claim_is_marked_at_its_opening(self):
        # Arrange
        entries = [_entry("s1", 1), _entry("auc", 1, 0.88)]
        # Act
        html = str(highlight_lines(_ONE_LINE, entries)[0])
        # Assert
        assert (
            html.startswith('Before. <mark class="lp-claim-span"'),
            html.count('data-claim-id="s1"'),
            'data-claim-id="auc"' in html,
        ) == (True, 1, True)

    def test_sentence_claim_located_on_another_line_is_not_marked_twice(self):
        # Arrange
        entries = [_entry("s2", 2), _entry("recall", 2, 0.7)]
        # Act
        lines = [str(h) for h in highlight_lines(_TWO_LINES, entries)]
        # Assert
        assert (
            lines[0].count('data-claim-id="s2"'),
            lines[1].count('data-claim-id="s2"'),
            'data-claim-id="recall"' in lines[1],
        ) == (1, 0, True)


# EOF
