"""Where brace-wrapping macros (``\\sclaim``, ``\\clewmark``, ...) sit in a TeX file.

Several manuscript macros print (part of) their LAST argument and use the
others as bookkeeping or a label:

* scitex-writer's sentence claim ``\\sclaim{id}{supports}{sentence}`` and
  an evidence provider's marker ``\\clewmark{id}{text}`` print the text; the id names
  a registered claim;
* ``\\noclaim{text}`` prints the text (it only exempts it from claim lint);
* ``\\footnote{text}`` prints a note;
* ``\\plannedexperiment{title}{text}`` prints a "[Placeholder: planned
  experiment] title" box around the text.

The printed argument usually holds other claims and may run over several
lines, so the opening (``\\sclaim{id}{supports}{``) and the brace closing
the printed argument are found here, on the WHOLE text with brace matching.
The paper renderer turns both into source-only syntax, shows a short
rendered label where the macro prints one, and marks a registered claim at
the opening, so the claims inside keep their own marks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape

__all__ = ["SentenceWrapper", "plain_id", "sentence_wrappers"]


@dataclass(frozen=True)
class _Macro:
    name: str
    #: arguments before the printed one
    leading: int
    #: index of the leading argument that names a registered claim, if any
    claim_arg: int | None = None
    #: rendered label at the opening (``{0}`` = first leading argument, escaped)
    opening: str = ""
    closing: str = ""


_MACROS = (
    _Macro("sclaim", 2, claim_arg=0),
    _Macro("clewmark", 1, claim_arg=0),
    _Macro("noclaim", 0),
    _Macro("footnote", 0, opening=" (", closing=")"),
    _Macro(
        "plannedexperiment",
        1,
        opening="[Placeholder: planned experiment] {0}: ",
    ),
)
_BY_NAME = {m.name: m for m in _MACROS}
_ARG = r"\{\s*([^{}]*?)\s*\}\s*"
_OPEN = re.compile(
    r"\\(?P<name>" + "|".join(m.name for m in _MACROS) + r")(?![A-Za-z@])\s*"
)


@dataclass(frozen=True)
class SentenceWrapper:
    """One piece of wrapper syntax on one line (0-based columns)."""

    start: int
    end: int
    #: the registered claim the opening names; ``None`` otherwise
    claim_id: str | None
    #: escaped html shown in the reader for this piece ("" = nothing)
    shown: str = ""


def plain_id(raw: str) -> str:
    """A claim id as registered: ``served\\_ready`` in TeX is ``served_ready``."""
    return raw.replace("\\_", "_").strip()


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
    """Wrapper syntax pieces by 1-based line number.

    An opening whose printed argument never closes, or whose leading
    arguments span lines, is left alone (it stays literal), so a malformed
    source is shown as written rather than half-hidden.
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
    for head in _OPEN.finditer(text):
        macro = _BY_NAME[head.group("name")]
        opening = re.compile(_ARG * macro.leading + r"\{").match(text, head.end())
        if opening is None:
            continue
        close = _closing(text, opening.end())
        if close is None:
            continue
        line, col = where(head.start())
        end_line, end_col = where(opening.end())
        if end_line != line:  # the opening itself spans lines: leave it literal
            continue
        args = opening.groups()
        claim = plain_id(args[macro.claim_arg]) if macro.claim_arg is not None else None
        label = (
            macro.opening.format(*(escape(a) for a in args)) if macro.opening else ""
        )
        found.setdefault(line, []).append(SentenceWrapper(col, end_col, claim, label))
        close_line, close_col = where(close)
        found.setdefault(close_line, []).append(
            SentenceWrapper(close_col, close_col + 1, None, escape(macro.closing))
        )
    for pieces in found.values():
        pieces.sort(key=lambda p: p.start)
    return found


# EOF
