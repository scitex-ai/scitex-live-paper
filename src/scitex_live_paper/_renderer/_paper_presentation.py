"""Present common TeX structure without executing it or changing claim markup."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath

from markupsafe import Markup, escape

from ._latex_inline import render_inline
from ._writer_figures import caption_close_line

_HEADING = re.compile(
    r"^(\s*\\(title|author|date|section|subsection|subsubsection|paragraph)\*?\s*\{)"
    r"((?:[^{}]|\{[^{}]*\})*)(\})(.*)$"
)
_LEVELS = {
    "title": 1,
    "section": 2,
    "subsection": 3,
    "subsubsection": 4,
    "paragraph": 5,
}
_BEGIN = re.compile(r"\\begin\s*\{\s*document\s*\}")
_END = re.compile(r"\\end\s*\{\s*document\s*\}")
_GRAPHICS = re.compile(r"\s*\\includegraphics(?:\[[^\]]*\])?\s*\{([^{}\r\n]*)\}\s*")


def _heading_markup(raw: str, html: Markup):
    match = _HEADING.fullmatch(raw)
    if match is None:
        return None
    prefix, close = str(escape(match[1])), str(escape(match[4]))
    tail = str(escape(match[5]))  # e.g. a \label after the heading
    rendered = str(html)
    # Only touch literal line boundaries. Never search/replace inside a
    # generated claim's attributes or unescape manuscript-supplied HTML.
    if rendered.startswith(prefix) and rendered.endswith(close + tail):
        middle = rendered[len(prefix) : len(rendered) - len(close + tail)]
        rendered = (
            '<span class="lp-tex-syntax">'
            + prefix
            + "</span>"
            + middle
            + '<span class="lp-tex-syntax">'
            + close
            + "</span>"
            + tail
        )
    return Markup(rendered), "lp-tex-" + match[2], _LEVELS.get(match[2])


def presentation_lines(
    text: str,
    highlighted: Sequence[Markup],
    *,
    is_latex=True,
    labels: Mapping[str, str | None] | None = None,
    figures: Mapping[str, Mapping[str, str]] | None = None,
    anchors: Mapping[str, str] | None = None,
    figure_caption: bool = False,
):
    """Keep one original line/claim anchor per row, adding presentation hints.

    Source mode reveals all original escaped syntax. Reader mode hides TeX
    setup, presents common headings and renders common inline LaTeX
    (symbols, dashes, emphasis, hidden labels/environments, ``\\ref`` links to
    *labels*); unknown body commands remain literal.
    No includes, graphics, macros, scripts or external resources are executed.
    A registered claim always stays visible, including one in setup text.

    *figures* maps a file stem to a figure the bundle ships (``{"id",
    "src"}``). An ``\\includegraphics`` whose file stem is there gets
    ``row["figure"]`` (a clickable thumbnail); any other keeps
    ``row["figure_note"]``. The TeX path only selects a shipped figure by
    name; it is never opened. *anchors* maps a label to the element id its
    ``\\ref`` links to (default ``lp-label-<label>``).

    *figure_caption* marks a writer caption file (``\\caption{...}`` spread
    over lines, see ``_writer_figures``): the brace closing the caption is
    shown in the source view only, like the ``\\caption{`` that opens it.
    """
    figures = figures or {}
    close = caption_close_line(text) if is_latex and figure_caption else None
    has_document = bool(_BEGIN.search(text))
    inside = not has_document
    ended = False
    rows = []
    for index, (raw, html) in enumerate(zip(text.splitlines(), highlighted, strict=True)):
        row = {
            "html": html,
            "kind": "",
            "heading": None,
            "figure_note": False,
            "figure": None,
        }
        if not is_latex:
            rows.append(row)
            continue
        begin, end = _BEGIN.search(raw), _END.search(raw)
        if begin:
            inside = True
        heading = _heading_markup(raw, html)
        has_claim = "<mark " in str(html)
        if heading:
            row["html"], row["kind"], row["heading"] = heading
        elif not raw.strip():
            row["kind"] = "lp-tex-paragraph"
        elif not has_claim and (
            not inside
            or ended
            or _BEGIN.fullmatch(raw.strip())
            or _END.fullmatch(raw.strip())
            or raw.strip() == r"\maketitle"
            or raw.lstrip().startswith("%")
            or _GRAPHICS.fullmatch(raw)
        ):
            row["kind"] = "lp-tex-source-only"
            graphic = _GRAPHICS.fullmatch(raw)
            if graphic:
                stem = PurePosixPath(graphic.group(1).strip()).stem
                row["figure"] = figures.get(stem)
                row["figure_note"] = row["figure"] is None
        if end:
            ended = True
        if index == close:
            if raw.strip() == "}":
                row["kind"] = "lp-tex-source-only"
            elif str(row["html"]).endswith("}"):
                row["html"] = Markup(
                    str(row["html"])[:-1] + '<span class="lp-tex-syntax">}</span>'
                )
        row["html"] = Markup(render_inline(str(row["html"]), labels, anchors))
        rows.append(row)
    return rows
