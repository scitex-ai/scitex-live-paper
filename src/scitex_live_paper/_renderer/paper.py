"""Highlighted-paper page: the manuscript text with registered claims marked.

Each registered claim's span (its stated text on its registered line; the
whole line when the text is not found verbatim there) is wrapped in a
``<mark class="lp-claim-span" data-support=...>`` linking to its minimal
evidence graph. Every other character of the manuscript is emitted as plain
escaped text: text that is not a registered claim is not assessed, so it is
never marked — not as supported, not as unsupported. Reader presentation
hides TeX setup; the source toggle reveals every original escaped line.

Rendered from the review packet only (``scitex_live_paper.evidence``), so
the highlights agree with the claims page and the machine adapter.

Navigation (``assets/paper.js``, a classic script so it also runs from
``file://``): selecting a mark (click, tap, Enter) opens an in-page evidence
panel with the claim's state, reason, stated vs source value, source and
locator, and its minimal evidence graph shown inline (the evidence provider's
drawing, the same one the claim's graph page shows; live-paper draws no claim
graph itself). A claims
navigator lists the claims needing inspection first; ``#claim-<id>`` deep
links open the panel and the browser's back/forward buttons step through the
claims opened. Without JavaScript every mark still links to its graph page
and every navigator entry to its mark.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import escape

from scitex_live_paper.evidence import (
    DECLARED,
    LABELS,
    SUPPORTED,
    SYMBOLS,
    claim_drawing,
    iter_entries,
    place_text,
    self_proof_line,
)

from .._paper_version import resolve_paper_version
from ._claim_marks import _mark, highlight_lines
from ._compiled_paper import compiled_presentation
from ..evidence._present_packet import record_day
from ._figure_claims import figure_texts
from ._latex_inline import collect_labels
from ._paper_presentation import presentation_lines
from ._sdk_header import copy_sdk_header_assets, header_context
from ._values import value_presentation
from ._words import translator
from ._writer_figures import (
    body_rank,
    caption_dir,
    caption_label,
    figure_number,
    is_body,
    is_figure_caption,
    missing_parts,
    number_figures,
    part_name,
    placed_number,
)

__all__ = ["PaperArtifacts", "claims_data", "highlight_lines", "render_paper"]

_RENDERER_DIR = Path(__file__).resolve().parent
_ASSETS_DIR = _RENDERER_DIR / "assets"
_TEMPLATES_DIR = _RENDERER_DIR / "templates"
_LATEX_SUFFIXES = {".tex", ".ltx"}
#: Assets the paper page loads, copied verbatim into ``<out>/assets/``.
_PAPER_ASSETS = (
    "claims.css",
    "support.css",
    "paper.css",
    "claim-panel.css",
    "graph-figure.js",
    "graph-layout.js",
    "paper-panel.js",
    "paper.js",
)


@dataclass(frozen=True)
class PaperArtifacts:
    paper_html: Path
    files: tuple[str, ...]
    #: ``{claim id: {"label", "name", "number"?, "caption"?}}`` for figure
    #: claims, named as the rendered text names them (``figure_texts``).
    figures: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)


#: Packet-entry keys the in-page panel reads (everything it shows).
_CLIENT_KEYS = (
    "claim_id",
    "location",
    "claim_type",
    "stated_text",
    "stated_value",
    "state",
    "label",
    "symbol",
    "reason",
    "needs_inspection",
    "declared_exception",
    "source",
    "details",
    "provider_status",
    "graph",
    "failing_nodes",
    "graph_error",
    "graph_url",
)


def claims_data(
    review: Mapping[str, Any],
    figures: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """The packet's entries as the paper page embeds them, needs-inspection first.

    Each entry is the packet entry (same keys, same values; the graph without
    its drawing's SVG text) plus ``drawing``: the claim graph's drawing as
    :func:`~scitex_live_paper.evidence.claim_drawing` resolves it, the same one
    the graph page shows (``None`` when there is no graph or no drawing);
    ``stated_display``: the stated value as the manuscript states it; and
    ``value_check``: how the source value relates to it (``None`` when the
    provider reported no source value); and ``source_place``: where in the source
    the value stands, in plain words. A figure claim (it states
    ``\\ref{fig:...}``) also gets ``figure`` (from *figures*, the rendered
    text's names; else its readable label) and reads as that name.
    """
    entries = list(iter_entries(review))
    named = {**figure_texts(entries), **(figures or {})}
    out = []
    for e in entries:
        item = {k: e.get(k) for k in _CLIENT_KEYS}
        item.update(value_presentation(e))
        item["source_place"] = place_text((e.get("source") or {}).get("locator"))
        if figure := named.get(e["claim_id"]):
            item["figure"] = dict(figure)
            item["stated_display"] = figure["name"]
        if isinstance(item.get("graph"), Mapping):
            item["graph"] = {k: v for k, v in item["graph"].items() if k != "rendering"}
        # The provider's drawing; else the browser draws the graph from its
        # data (graph-layout.js).
        item["drawing"] = claim_drawing(e)
        out.append(item)
    return out


def manuscript_text_entries(
    review: Mapping[str, Any],
) -> dict[str, list[Mapping[str, Any]]]:
    """Group claims by text source, excluding PDF regions."""
    by_file: dict[str, list[Mapping[str, Any]]] = {}
    for entry in iter_entries(review):
        source = entry["location"].get("file")
        if source and Path(source).suffix.lower() != ".pdf":
            by_file.setdefault(source, []).append(entry)
    return by_file


def render_paper(
    review: Mapping[str, Any],
    out_dir: str | Path,
    *,
    text_root: str | Path | None = None,
    claims_url: str = "claims.html",
    title: str | None = None,
    project_label: str | None = None,
    paper_version: Any = None,
    read_text: Callable[[str], str | None] | None = None,
    asset_url: Callable[[str], str] | None = None,
    inline: bool = False,
    compiled_html: str | None = None,
    figures: Mapping[str, Mapping[str, str]] | None = None,
    list_names: Callable[[str], Iterable[str]] | None = None,
    language: str = "en",
    paper_pdf: bool = False,
) -> PaperArtifacts | None:
    """Render ``paper.html`` from *review*; ``None`` when no source text is readable.

    Manuscript files named by the claims' ``location.file`` are read relative
    to *text_root* (default: the packet's ``project_root``).
    A host may supply ``read_text`` to resolve every source through its own
    authorized storage capability, and ``asset_url`` to bind resource URLs.
    ``figures`` (``{stem: {"id", "src"}}``, from
    :func:`~scitex_live_paper._renderer._figures.figure_entries`) turns each
    ``\\includegraphics`` of a shipped figure into a clickable thumbnail.

    A scitex-writer document's figures (``_writer_figures``) are laid out as
    the writer compiles them: each caption file becomes "Figure N" with its
    shipped thumbnail, placed where the body puts ``\\scitexfig{NN}`` or else
    in a Figures section after the text, and ``\\ref`` to its label reads
    "Figure N". ``list_names(directory)`` (file names in a manuscript
    directory) lets figures no claim is located in appear too.
    ``language`` ("ja" or "en") is that of the words around the text.

    Only the files a registered claim stands in are shown. The writer's other
    parts (``list_names`` finds them) are named above the text, and with
    ``paper_pdf`` the reader is told that the PDF has them.
    """
    base = text_root or review.get("project_root")
    if base is None and read_text is None and compiled_html is None:
        return None
    root = Path(base) if base is not None else None
    by_file = manuscript_text_entries(review) if compiled_html is None else {}

    names = set(by_file)
    if list_names is not None:
        for directory in sorted({d for rel in by_file if (d := caption_dir(rel))}):
            for name in list_names(directory) or ():
                candidate = f"{directory}/{name}"
                if is_figure_caption(candidate):
                    names.add(candidate)

    # The writer's parts no registered claim stands in: named, not shown.
    beside = {str(PurePosixPath(d).parents[1]) for rel in by_file if (d := caption_dir(rel))}
    missing = [] if list_names is None else missing_parts(
        by_file, (f"{d}/{name}" for d in sorted(beside) for name in list_names(d) or ())
    )

    texts = {}
    for rel in sorted(names, key=body_rank):
        if read_text is not None:
            text = read_text(rel)
            if text is None:
                continue
        else:
            path = Path(rel) if Path(rel).is_absolute() else root / rel
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        texts[rel] = text
    # \ref links resolve across every rendered file, not only the current one.
    labels = collect_labels(
        t for rel, t in texts.items() if Path(rel).suffix.lower() in _LATEX_SUFFIXES
    )
    writer = _writer_figures(texts, labels, figures or {}, by_file)
    anchors = {key: f["anchor"] for f in writer.values() if (key := f["label"])}
    figure_claims = figure_texts(iter_entries(review), labels, texts)

    registered = {e["claim_id"]: e for e in iter_entries(review)}
    anchored: set[str] = set()

    def section(rel: str) -> dict[str, Any]:
        text = texts[rel]
        lines = highlight_lines(
            text, by_file.get(rel, []), registered=registered, anchored=anchored
        )
        is_latex = Path(rel).suffix.lower() in _LATEX_SUFFIXES
        return {
            "file": rel,
            "name": part_name(rel),
            "lines": lines,
            "is_latex": is_latex,
            "figure": writer.get(rel),
            "reader_lines": presentation_lines(
                text,
                lines,
                is_latex=is_latex,
                labels=labels,
                figures=figures,
                anchors=anchors,
                figure_caption=rel in writer,
            ),
        }

    sections = [section(rel) for rel in texts if rel not in writer]
    figure_sections = {rel: section(rel) for rel in writer}
    placed = _place_figures(sections, texts, figure_sections)
    end_figures = [
        figure_sections[rel]
        for rel in sorted(writer, key=lambda r: writer[r]["number"])
        if rel not in placed
    ]
    if not sections and not end_figures and compiled_html is None:
        return None

    out_dir = Path(out_dir).expanduser().resolve()
    (out_dir / "assets").mkdir(parents=True, exist_ok=True)
    for name in _PAPER_ASSETS:
        (out_dir / "assets" / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(_ASSETS_DIR / name, out_dir / "assets" / name)
    copy_sdk_header_assets(out_dir)

    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "htm", "xml", "j2"]),
        keep_trailing_newline=True,
    )
    entries = list(iter_entries(review))
    compiled = None
    headings = []
    if compiled_html is not None:
        marks = {
            entry["claim_id"]: _mark(entry, "\x00").split("\x00", 1)
            for entry in entries
        }
        compiled, headings = compiled_presentation(compiled_html, marks)
    asset = asset_url if asset_url is not None else str
    tr = translator(language)
    html = env.get_template("paper.html.j2").render(
        title=title or "Live Paper — Paper",
        language=language,
        tr=tr,
        inline=inline,
        compiled=compiled,
        headings=headings,
        review=review,
        present_now=bool(review.get("present")),
        record_day=record_day(review),
        self_proof=review.get("self_proof"),
        self_proof_line=self_proof_line(review.get("self_proof")),
        symbols=SYMBOLS,
        sections=sections,
        figure_sections=end_figures,
        missing=missing,
        missing_parts=tr(", ").join(tr(part) for part in missing),
        paper_pdf=paper_pdf,
        claims_url=claims_url,
        nav_groups=[
            ("Needs inspection", [e for e in entries if e["needs_inspection"]]),
            (LABELS[DECLARED], [e for e in entries if e["state"] == DECLARED]),
            ("Supported", [e for e in entries if e["state"] == SUPPORTED]),
        ],
        claims_data=[] if inline else claims_data(review, figure_claims),
        figure_claims=figure_claims,
        css_url=asset("assets/claims.css"),
        support_css_url=asset("assets/support.css"),
        paper_css_url=asset("assets/paper.css"),
        claim_panel_css_url=asset("assets/claim-panel.css"),
        graph_figure_js_url=asset("assets/graph-figure.js"),
        graph_layout_js_url=asset("assets/graph-layout.js"),
        paper_panel_js_url=asset("assets/paper-panel.js"),
        paper_js_url=asset("assets/paper.js"),
        **header_context(
            paper_version=resolve_paper_version(paper_version),
            project_label=project_label, asset_url=asset_url),
    )
    dest = out_dir / "paper.html"
    dest.write_text(html, encoding="utf-8")
    return PaperArtifacts(
        paper_html=dest,
        files=tuple(s["file"] for s in [*sections, *figure_sections.values()]),
        figures=figure_claims,
    )


def _writer_figures(
    texts: Mapping[str, str],
    labels: dict[str, str | None],
    figures: Mapping[str, Mapping[str, str]],
    by_file: Mapping[str, list[Mapping[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """``{caption path: figure}`` for the writer captions in *texts*.

    Each figure is ``{"number", "name", "anchor", "label", "thumbnail"}``;
    the thumbnail is the shipped figure named like the caption file or its
    label (``fig:<name>``), or like the source file of the figure claim made
    in that caption (*by_file*; a bundle may ship it under that name), else None. Names each caption's label in *labels*
    "Figure N" (a caption file holds no figure environment to count).
    """
    captions = [rel for rel in texts if is_figure_caption(rel)]
    numbers = number_figures(
        captions, {rel: text for rel, text in texts.items() if is_body(rel)}
    )
    out = {}
    for rel in captions:
        stem = PurePosixPath(rel).stem
        label = caption_label(texts[rel])
        key = str(escape(label)) if label else None
        name = f"Figure {numbers[rel]}"
        if key:
            labels[key] = name
        thumbnail = figures.get(stem)
        if thumbnail is None and label:
            thumbnail = figures.get(label.rpartition(":")[2])
        for entry in by_file.get(rel, []):
            source = (entry.get("source") or {}).get("file")
            if thumbnail is None and source:
                if entry.get("claim_type") == "figure":
                    thumbnail = figures.get(PurePosixPath(source).stem)
        out[rel] = {
            "number": numbers[rel],
            "name": name,
            "anchor": str(escape("lp-writer-figure-" + stem)),
            "label": key,
            "thumbnail": thumbnail,
        }
    return out


def _place_figures(
    sections: list[dict[str, Any]],
    texts: Mapping[str, str],
    figure_sections: Mapping[str, dict[str, Any]],
) -> set[str]:
    """Attach each figure a body places (``\\scitexfig{NN}``) to that line.

    Returns the captions placed; the rest go to the Figures section.
    """
    by_number = {
        (caption_dir(rel), figure_number(PurePosixPath(rel).stem)): rel
        for rel in figure_sections
    }
    placed: set[str] = set()
    for body in sections:
        if not is_body(body["file"]) or not body["is_latex"]:
            continue
        directory = caption_dir(body["file"])
        raw_lines = texts[body["file"]].splitlines()
        for raw, row in zip(raw_lines, body["reader_lines"], strict=True):
            number = placed_number(raw)
            rel = by_number.get((directory, number)) if number else None
            if rel is None or rel in placed:
                continue
            placed.add(rel)
            row["placed"] = figure_sections[rel]
            row["kind"] = "lp-tex-source-only"
    return placed
