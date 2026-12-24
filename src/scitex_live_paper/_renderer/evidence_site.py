"""Evidence pages of the static site, all rendered from ONE review packet.

Emits, beside the existing pages:

- ``paper.html`` — the manuscript with each registered claim marked by state;
- ``claim-graph-*.html`` — one minimal-evidence-graph page per claim;
- ``review.json`` / ``review.txt`` — the same packet for an AI reviewer.

The claims page and the landing page receive the same packet object, so
every human surface and the machine adapter agree by construction.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scitex_sdk.host import AccessError

from scitex_live_paper.bundle import Bundle
from scitex_live_paper.evidence import (
    EvidenceError,
    build_review_packet,
    collect_report,
    find_provider,
    iter_entries,
    load_report,
    review_text,
)

from .._files._members import open_figure
from .._paper_version import resolve_paper_version
from ._figure_claims import figure_texts
from ._figures import MAX_FIGURE_BYTES, figure_entries
from .dag import claim_graph_filename, render_claim_graph
from .paper import render_paper

__all__ = [
    "EvidenceError",
    "EvidencePages",
    "render_evidence_pages",
    "resolve_evidence_report",
    "write_review",
]


@dataclass(frozen=True)
class EvidencePages:
    packet: Mapping[str, Any]
    paper_html: Path | None
    paper_url: str | None
    review_json: Path
    review_txt: Path
    graph_pages: tuple[Path, ...]
    #: Figure claims as the manuscript text names them ("Figure 1"), for the
    #: viewer's panel (``PaperArtifacts.figures``); empty without the text.
    figures: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)


def resolve_evidence_report(
    bundle: Bundle,
    *,
    report_path: str | Path | None = None,
    provider: str | None = None,
    project_root: str | Path | None = None,
) -> Mapping[str, Any] | None:
    """The evidence report for *bundle*, or ``None`` when none was asked for.

    A report file wins; otherwise the named (or single installed) provider
    assesses *project_root* (default: the bundle directory), restricted to
    the bundle's claims.
    """
    if report_path is not None:
        return load_report(report_path)
    if provider is None and project_root is None:
        return None
    _name, adapter = find_provider(provider)
    root = str(Path(project_root or bundle.root).expanduser().resolve())
    claim_ids = [c.claim_id for c in bundle.claims] or None
    return collect_report(adapter, root, claim_ids=claim_ids)


def bundle_figures(bundle: Bundle) -> dict[str, dict[str, str]]:
    """``{stem: {"id", "src"}}`` for the figures in the bundle's ``figz/``.

    The hub passed these to the paper page; the static render did not, so a
    rendered site (and its single file) showed no figure thumbnails although
    the bundle ships them. Only regular files directly in ``figz/`` are read
    (no symbolic link is followed), each within ``MAX_FIGURE_BYTES``.
    """
    try:
        with os.scandir(Path(bundle.figz_dir)) as entries:
            names = [e.name for e in entries if e.is_file(follow_symlinks=False)]
    except OSError:
        return {}

    def read(name: str) -> bytes | None:
        try:
            with open_figure(bundle, name) as stream:
                content = stream.read(MAX_FIGURE_BYTES + 1)
        except (OSError, AccessError):
            return None
        return content if len(content) <= MAX_FIGURE_BYTES else None

    return figure_entries(names, read)


def _names_under(text_root: str | Path):
    """``list_names(directory)`` for :func:`render_paper`: file names in a
    manuscript directory under *text_root*, so a writer figure's caption file
    that no claim is located in still appears."""
    root = Path(text_root).expanduser().resolve()

    def list_names(directory: str) -> list[str]:
        target = (root / directory).resolve()
        if root not in target.parents and target != root:
            return []
        try:
            return sorted(p.name for p in target.iterdir() if p.is_file())
        except OSError:
            return []

    return list_names


def write_review(packet: Mapping[str, Any], out_dir: Path) -> tuple[Path, Path]:
    """Write ``review.json`` + ``review.txt`` (the machine-readable adapter)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    as_json = out_dir / "review.json"
    as_text = out_dir / "review.txt"
    as_json.write_text(
        json.dumps(packet, indent=2, default=str) + "\n", encoding="utf-8"
    )
    as_text.write_text(review_text(packet) + "\n", encoding="utf-8")
    return as_json, as_text


def render_evidence_pages(
    report: Mapping[str, Any],
    out_dir: str | Path,
    *,
    bundle: Bundle | None = None,
    project_label: str | None = None,
    text_root: str | Path | None = None,
    paper_version: Any = None,
) -> EvidencePages:
    """Build the review packet from *report* and render every evidence page.

    Manuscript text is read from *text_root*: the project the report
    assessed. A 1.3.0 report omits ``project_root`` (a build-host path), so
    the caller names the root; a 1.2.x report's ``project_root`` is the
    fallback, then the bundle directory.
    """
    out = Path(out_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    urls = {
        c["claim_id"]: claim_graph_filename(c["claim_id"]) for c in report["claims"]
    }
    packet = build_review_packet(
        report, urls, self_proof=bundle.self_proof if bundle else None
    )

    text_root = (
        text_root
        or packet.get("project_root")
        or (str(bundle.root) if bundle else None)
    )
    version = resolve_paper_version(
        paper_version,
        bundle.paper_state if bundle else None,
        bundle.root if bundle else None,
    )
    paper = render_paper(
        packet,
        out,
        paper_version=version,
        text_root=text_root,
        project_label=project_label,
        figures=bundle_figures(bundle) if bundle else None,
        list_names=_names_under(text_root) if text_root else None,
        paper_pdf=bool(bundle and bundle.manuscript_path.suffix.lower() == ".pdf"),
    )
    paper_url = "paper.html" if paper is not None else None

    entries = list(iter_entries(packet))
    figures = {**figure_texts(entries), **(paper.figures if paper else {})}
    pages = tuple(
        render_claim_graph(
            e,
            out,
            paper_url=paper_url,
            project_label=project_label,
            paper_version=version,
            # A figure claim's page is headed by its name, not its \ref.
            stated_display=(figures.get(e["claim_id"]) or {}).get("name"),
        )
        for e in entries
    )
    review_json, review_txt = write_review(packet, out)
    return EvidencePages(
        packet=packet,
        paper_html=paper.paper_html if paper else None,
        paper_url=paper_url,
        review_json=review_json,
        review_txt=review_txt,
        graph_pages=pages,
        figures=figures,
    )
