"""A scitex-writer manuscript's figures, numbered and placed as the writer assembles them.

scitex-writer keeps each figure's caption body (``\\caption{...}`` and its
``\\label{...}``) in ``<doc>/contents/figures/caption_and_media/NN_<name>.tex``,
next to the figure's media; the body text never holds the float. When the
manuscript compiles, every MAIN caption (``NN_<name>.tex``; a panel
``NNa_<name>`` has none) becomes a figure float. A body file may place one
inline with ``\\scitexfig{NN}``; every figure it does not place collects in
the "Figures" section at the end, in file-name order. LaTeX numbers floats
in order of appearance, so placed figures come first, in the order the body
places them, and the rest follow in file-name order.

Paths are manuscript-relative POSIX strings (as claims locate them). Nothing
here opens a file.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import PurePosixPath

__all__ = [
    "BODY_FILES",
    "body_rank",
    "caption_close_line",
    "caption_dir",
    "caption_label",
    "figure_number",
    "is_body",
    "part_name",
    "missing_parts",
    "is_figure_caption",
    "number_figures",
    "order_figures",
    "placed_number",
]

#: The body files of a writer document, in the order its base.tex inputs them.
BODY_FILES = (
    "highlights",
    "graphical_abstract",
    "abstract",
    "wordcount",
    "introduction",
    "methods",
    "results",
    "discussion",
    "data_availability",
    "additional_info",
)
#: The parts of a paper a reader looks for, and their names.
_PARTS = {
    "abstract": "Abstract",
    "introduction": "Introduction",
    "methods": "Methods",
    "results": "Results",
    "discussion": "Discussion",
}
_COMMENT = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
_PLACE = re.compile(r"\\scitexfig\s*\{\s*([^{}\s]+)\s*\}")
_PLACE_LINE = re.compile(r"\s*" + _PLACE.pattern + r"\s*(?:%.*)?")
_LABEL = re.compile(r"\\label\s*\{\s*([^{}]*?)\s*\}")
_CAPTION = re.compile(r"\\caption\s*(?:\[[^\]]*\])?\s*\{")


def _path(path: str) -> PurePosixPath:
    return PurePosixPath(str(path).replace("\\", "/"))


def is_body(path: str) -> bool:
    """A ``.tex`` file directly in a writer document's ``contents/``."""
    p = _path(path)
    return p.suffix == ".tex" and p.parent.name == "contents"


def part_name(path: str) -> str:
    """How a reader knows a manuscript file: its part ("Results"), else its file name."""
    p = _path(path)
    return _PARTS.get(p.stem, p.name) if is_body(path) else p.name


def missing_parts(shown: Iterable[str], present: Iterable[str]) -> list[str]:
    """Names of the paper's parts among *present* that *shown* leaves out, in reading order."""
    shown = set(shown)
    left = [f for f in set(present) - shown if is_body(f) and _path(f).stem in _PARTS]
    return [part_name(f) for f in sorted(left, key=body_rank)]


def _is_panel(stem: str) -> bool:
    digits = len(stem) - len(stem.lstrip("0123456789"))
    return 0 < digits < len(stem) and stem[digits].isalpha()


def is_figure_caption(path: str) -> bool:
    """A MAIN figure caption: ``contents/figures/caption_and_media/<digit>*.tex``."""
    p = _path(path)
    return (
        p.suffix == ".tex"
        and len(p.parts) >= 4
        and p.parent.name == "caption_and_media"
        and p.parent.parent.name == "figures"
        and p.parent.parent.parent.name == "contents"
        and p.stem[:1].isdigit()
        and not _is_panel(p.stem)
    )


def caption_dir(path: str) -> str | None:
    """The caption directory of the writer document a body or caption file belongs to."""
    p = _path(path)
    if is_figure_caption(path):
        return p.parent.as_posix()
    if is_body(path):
        return (p.parent / "figures" / "caption_and_media").as_posix()
    return None


def figure_number(stem: str) -> str:
    """The writer's figure number: ``01_overview`` -> ``01`` (``\\scitexfig{01}``)."""
    head = stem.split("_", 1)[0]
    return head if head.isdigit() else stem


def body_rank(path: str) -> tuple[int, str]:
    """Sort key putting a writer document's body files in base.tex order."""
    p = _path(path)
    if is_body(path) and p.stem in BODY_FILES:
        return BODY_FILES.index(p.stem), str(path)
    return len(BODY_FILES), str(path)


def caption_label(text: str) -> str | None:
    """The first ``\\label`` of a caption file (comments ignored), else None."""
    found = _LABEL.search(_COMMENT.sub("", text))
    return found.group(1) if found else None


def placed_number(line: str) -> str | None:
    """``NN`` when *line* is only a ``\\scitexfig{NN}`` placement, else None."""
    found = _PLACE_LINE.fullmatch(line)
    return found.group(1) if found else None


def order_figures(captions: Iterable[str], bodies: Iterable[str]) -> list[str]:
    """One writer document's caption paths in the order LaTeX numbers them.

    *bodies* are the document's body texts in reading order: the figures they
    place (``\\scitexfig{NN}``) come first, in placement order; the rest
    follow in file-name order, as in the end "Figures" section.
    """
    mains = sorted(
        {c for c in captions if is_figure_caption(c)}, key=lambda c: _path(c).name
    )
    by_number: dict[str, str] = {}
    for caption in mains:
        by_number.setdefault(figure_number(_path(caption).stem), caption)
    placed: list[str] = []
    for text in bodies:
        for found in _PLACE.finditer(_COMMENT.sub("", text)):
            caption = by_number.get(found.group(1))
            if caption is not None and caption not in placed:
                placed.append(caption)
    return placed + [c for c in mains if c not in placed]


def number_figures(
    captions: Iterable[str], bodies: Mapping[str, str]
) -> dict[str, int]:
    """``{caption path: N}`` for every writer figure, numbered per document.

    *bodies* maps body-file paths to their texts; only those of the caption's
    own document (same ``contents/``) can place its figures.
    """
    groups: dict[str, list[str]] = {}
    for caption in captions:
        if is_figure_caption(caption):
            groups.setdefault(caption_dir(caption), []).append(caption)
    numbers: dict[str, int] = {}
    for directory, members in groups.items():
        texts = [
            bodies[p]
            for p in sorted(bodies, key=body_rank)
            if is_body(p) and caption_dir(p) == directory
        ]
        for n, caption in enumerate(order_figures(members, texts), start=1):
            numbers[caption] = n
    return numbers


def caption_close_line(text: str) -> int | None:
    """0-based line of the brace closing the first ``\\caption{``, else None."""
    lines = text.splitlines()
    clean = [_COMMENT.sub("", line) for line in lines]
    for index, line in enumerate(clean):
        opening = _CAPTION.search(line)
        if opening is None:
            continue
        depth, start = 1, opening.end()
        for at in range(index, len(clean)):
            current = clean[at]
            column = start if at == index else 0
            while column < len(current):
                char = current[column]
                if char == "\\":
                    column += 2
                    continue
                if char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        return at
                column += 1
        return None
    return None
