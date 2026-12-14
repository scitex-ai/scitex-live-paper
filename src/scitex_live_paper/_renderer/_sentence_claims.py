"""Where the ``\\sclaim{id}{supports}{sentence}`` wrappers sit in a TeX file.

scitex-writer's sentence claim prints its third argument unchanged; the id
and the supports are bookkeeping. The reader should therefore show only the
sentence. The sentence usually holds other claims (``\\vclaim{...}``) and may
run over several lines, so the opening ``\\sclaim{id}{supports}{`` and the
brace that closes the sentence are found here, on the WHOLE text with brace
matching, and the paper renderer turns both into source-only syntax (shown
in the source view, hidden in the reader). A registered sentence claim gets
its mark at the opening, so the sentence's own evidence is one click away
while the claims inside it keep theirs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["SentenceWrapper", "sentence_wrappers"]

_OPEN = re.compile(
    r"\\sclaim(?![A-Za-z@])\s*\{\s*(?P<id>[^{}]*?)\s*\}\s*\{[^{}]*\}\s*\{"
)


@dataclass(frozen=True)
class SentenceWrapper:
    """One piece of ``\\sclaim`` syntax on one line (0-based columns)."""

    start: int
    end: int
    #: the sentence claim's id on the opening; ``None`` on the closing brace
    claim_id: str | None


def _closing(text: str, pos: int) -> int | None:
    """Index of the ``}`` closing the group opened just before *pos*."""
    depth = 1
    i = pos
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2  # \{ \} \\ and commands never open or close a group
            continue
        if ch == "%":
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def sentence_wrappers(text: str) -> dict[int, list[SentenceWrapper]]:
    """``\\sclaim`` syntax pieces by 1-based line number.

    An opening whose sentence never closes is left alone (it stays literal),
    so a malformed source is shown as written rather than half-hidden.
    """
    starts = [0]
    starts.extend(m.end() for m in re.finditer(r"\n", text))

    def where(index: int) -> tuple[int, int]:
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= index:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1, index - starts[lo]

    found: dict[int, list[SentenceWrapper]] = {}
    for match in _OPEN.finditer(text):
        close = _closing(text, match.end())
        if close is None:
            continue
        line, col = where(match.start())
        end_line, end_col = where(match.end())
        if end_line != line:  # the opening itself spans lines: leave it literal
            continue
        found.setdefault(line, []).append(
            SentenceWrapper(col, end_col, match.group("id"))
        )
        close_line, close_col = where(close)
        found.setdefault(close_line, []).append(
            SentenceWrapper(close_col, close_col + 1, None)
        )
    for pieces in found.values():
        pieces.sort(key=lambda p: p.start)
    return found


# EOF
