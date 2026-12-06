"""Reader text for figure claims: the figure's label and caption, never raw LaTeX.

A figure claim states a reference (``\\ref{fig:<name>}``) and is located at
the figure's ``\\label`` line, inside the caption that describes it. The
reader shows the label and that caption as plain text. Display only: the
claim record (``claims.json``) is not changed.
"""

from __future__ import annotations

import re

__all__ = ["caption_before", "figure_label", "plain_caption"]

_REF = re.compile(r"^\s*\\(?:ref|autoref|cref|Cref)\s*\{\s*([^{}]+?)\s*\}\s*$")
_CAPTION = re.compile(r"\\caption\s*(?:\[[^\]]*\])?\s*\{")
_COMMENT = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
_SPACING = re.compile(
    r"\\(?:smallskip|medskip|bigskip|newline|par|noindent|centering)\b|\\\\"
)
_COMMAND = re.compile(r"\\[A-Za-z]+\*?")
_SPACES = re.compile(r"\s+")
#: Characters TeX writes escaped (``\{``, ``\%`` ...), shown as themselves.
_ESCAPES = "{}%&_#$"
_ESCAPED = re.compile(r"\\([{}%&_#$])")
_HOLD = 0xE000  # private-use code points hold escapes while TeX is stripped
#: Longest caption the reader shows; longer ones end with an ellipsis.
MAX_CAPTION_CHARS = 600


def figure_label(claim_value: object) -> str | None:
    """``fig:<name>`` from a figure claim's stated ``\\ref{fig:<name>}``, else None."""
    if not isinstance(claim_value, str):
        return None
    found = _REF.match(claim_value)
    return found.group(1) if found else None


def _braced(text: str, start: int) -> str | None:
    """The text inside the brace group opening just before *start*, or None."""
    depth = 1
    for at in range(start, len(text)):
        char = text[at]
        if char == "\\":
            continue
        if char == "{" and text[at - 1] != "\\":
            depth += 1
        elif char == "}" and text[at - 1] != "\\":
            depth -= 1
            if depth == 0:
                return text[start:at]
    return None


def plain_caption(tex: str) -> str:
    """A caption's TeX as one line of plain text (commands dropped, groups kept)."""
    text = _SPACING.sub(" ", tex)
    # Escaped characters survive as themselves (held in private-use code
    # points while grouping braces, math shifts and commands are dropped).
    text = _ESCAPED.sub(lambda m: chr(_HOLD + _ESCAPES.index(m.group(1))), text)
    text = _COMMAND.sub("", text)
    text = text.replace("{", "").replace("}", "").replace("$", "").replace("~", " ")
    text = "".join(
        _ESCAPES[ord(c) - _HOLD] if _HOLD <= ord(c) < _HOLD + len(_ESCAPES) else c
        for c in text
    )
    text = _SPACES.sub(" ", text).strip()
    if len(text) > MAX_CAPTION_CHARS:
        text = text[: MAX_CAPTION_CHARS - 1].rstrip() + "…"
    return text


def caption_before(tex: str, line_number: int | None) -> str | None:
    """Plain text of the last ``\\caption{...}`` starting at or before *line_number*.

    *line_number* is 1-based (the claim's location, the figure's ``\\label``
    line); ``None`` means the end of the file. Comments are ignored. Returns
    None when no complete caption precedes the line.
    """
    text = _COMMENT.sub("", tex)
    lines = text.splitlines(keepends=True)
    if line_number is not None:
        if line_number < 1:
            return None
        text = "".join(lines[:line_number])
    starts = list(_CAPTION.finditer(text))
    if not starts:
        return None
    body = _braced(_COMMENT.sub("", tex), starts[-1].end())
    if body is None:
        return None
    return plain_caption(body) or None
