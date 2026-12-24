"""PDF.js viewer page renderer (issue #4).

Emits the static ``viewer.html`` + sibling assets that load the manuscript
PDF in a vendored PDF.js build and overlay clickable claim-anchor regions
read from ``claims.json``.

Boundary
--------
This module is a **pure renderer**. It does:

  - render the HTML template,
  - copy the vendored PDF.js bundle, the viewer CSS / JS, the manuscript
    PDF, and ``claims.json`` into the output site directory,
  - return the path of the generated ``viewer.html``.

It does **not** validate the claim schema or invent new fields — the
claim model is owned upstream by the claim registry that wrote
claims.json (see ``scitex_live_paper.bundle``).
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:  # Jinja2 is a project dep; the explicit guard keeps the import error
    # actionable when the dev forgot ``pip install -e .``.
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ImportError as exc:  # pragma: no cover - defensive
    raise RuntimeError(
        "scitex-live-paper viewer renderer requires Jinja2 — "
        "install the package (or `pip install jinja2`)"
    ) from exc

from scitex_live_paper._vendor import PDFJS_DIR
from scitex_live_paper.bundle import Bundle

from .._paper_version import resolve_paper_version
from ._citations import citation_claims
from ..evidence._present_packet import bundle_day
from ._sdk_header import copy_sdk_header_assets, header_context
from .paper import claims_data
from ._words import translator

__all__ = ["PDFJS_VERSION", "ViewerArtifacts", "render_viewer"]

# Vendored PDF.js build version (see _django/static/live_paper/pdfjs/README.md).
PDFJS_VERSION = "4.7.76"

_RENDERER_DIR = Path(__file__).resolve().parent
_ASSETS_DIR = _RENDERER_DIR / "assets"
_TEMPLATES_DIR = _RENDERER_DIR / "templates"
_PDFJS_DIR = PDFJS_DIR  # the single packaged copy, shared with Django
_VIEWER_CSS = _ASSETS_DIR / "viewer.css"
_VIEWER_JS = _ASSETS_DIR / "viewer.js"
_PDFJS_MAIN = "pdf.min.mjs"
_PDFJS_WORKER = "pdf.worker.min.mjs"
#: the shared evidence panel (with an evidence report): styles and scripts
_EVIDENCE_PANEL_ASSETS = (
    "support.css",
    "claim-panel.css",
    "graph-figure.js",
    "graph-layout.js",
    "paper-panel.js",
    "viewer-evidence-panel.js",
)

_OUTPUT_LAYOUT = {
    # destination path RELATIVE to out_dir → source path
    "viewer.html": None,  # written from template, sentinel
    "manuscript.pdf": None,  # populated from bundle.manuscript_path
    "claims.json": None,  # populated from bundle.root / "claims.json"
    "assets/viewer.css": _VIEWER_CSS,
    "assets/viewer.js": _VIEWER_JS,
    f"assets/pdfjs/{_PDFJS_MAIN}": _PDFJS_DIR / _PDFJS_MAIN,
    f"assets/pdfjs/{_PDFJS_WORKER}": _PDFJS_DIR / _PDFJS_WORKER,
}


@dataclass(frozen=True)
class ViewerArtifacts:
    """The paths the renderer wrote, returned so callers can wire the CLI."""

    viewer_html: Path
    manuscript_pdf: Path
    claims_json: Path
    css: Path
    js: Path
    pdfjs_main: Path
    pdfjs_worker: Path


def _jinja_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "htm", "xml", "j2"]),
        keep_trailing_newline=True,
    )


def _copy_into(
    out_dir: Path, rel_dest: str, source: Path, copy=shutil.copyfile
) -> Path:
    dest = out_dir / rel_dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    copy(source, dest)
    return dest


def _citations(claims_json: Path) -> dict[str, Any]:
    """The citation claims of *claims_json*, as the hub reader lists them."""
    try:
        raw = json.loads(claims_json.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = None
    return citation_claims(raw)


def render_viewer(
    bundle: Bundle,
    out_dir: str | Path,
    *,
    title: str | None = None,
    project_label: str | None = None,
    paper_version: Any = None,
    review: Mapping[str, Any] | None = None,
    figures: Mapping[str, Mapping[str, Any]] | None = None,
    copy: Callable[[Path, Path], Any] = shutil.copyfile,
) -> ViewerArtifacts:
    """Render the M1 PDF.js viewer page for *bundle* into *out_dir*.

    Parameters
    ----------
    bundle
        Loaded :class:`scitex_live_paper.bundle.Bundle`.
    out_dir
        Output directory. Created if it does not exist. Existing files at
        the canonical paths (``viewer.html`` / ``assets/...``) are
        overwritten so the renderer is idempotent.
    title
        Optional page title; defaults to ``"Live Paper — Viewer"``.
    project_label
        Optional project name shown as static text in the SDK header's
        project slot. Static export has no project provider, so there is
        no interactive picker — the slot stays empty when this is None.
    review
        The evidence packet, when an evidence report exists. A click on a
        claim anchor then opens the shared evidence panel (state, stated vs
        source value, where the evidence broke, the minimal evidence graph),
        the same as on the annotated paper page; without it, the claim's
        fields from ``claims.json``.
    figures
        Figure claims as the manuscript text names them
        (``EvidencePages.figures``): a figure claim's panel title reads
        "Figure 1", not its ``\\ref``. Without it, its readable label.
    copy
        ``copy(source, target)`` for the bundle's own files; a host passes
        one that reads them as its other downloads do.

    Returns
    -------
    ViewerArtifacts
        Resolved paths of every artefact written, so the caller (CLI) can
        wire ``index.html`` links without re-deriving them.
    """
    out_dir = Path(out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "assets").mkdir(exist_ok=True)
    (out_dir / "assets" / "pdfjs").mkdir(exist_ok=True)

    # 1. Copy the static, file-sourced artefacts.
    css_dest = _copy_into(out_dir, "assets/viewer.css", _VIEWER_CSS)
    js_dest = _copy_into(out_dir, "assets/viewer.js", _VIEWER_JS)
    _copy_into(out_dir, "assets/viewer-nav.js", _ASSETS_DIR / "viewer-nav.js")
    # Canonical SDK AppHeader (header-parity): its CSS/JS travel with the
    # site so the component mounts over http(s). file:// keeps the static
    # fallback title line (module scripts don't run there — documented in
    # docs/dev-quickstart.md).
    copy_sdk_header_assets(out_dir)
    pdfjs_main_dest = _copy_into(
        out_dir, f"assets/pdfjs/{_PDFJS_MAIN}", _PDFJS_DIR / _PDFJS_MAIN
    )
    pdfjs_worker_dest = _copy_into(
        out_dir, f"assets/pdfjs/{_PDFJS_WORKER}", _PDFJS_DIR / _PDFJS_WORKER
    )

    # 2. Copy the bundle's manuscript and claims.json (read-only consumers).
    if bundle.manuscript_path.suffix.lower() != ".pdf":
        raise ValueError(
            f"viewer expects a PDF manuscript, got {bundle.manuscript_path.suffix!r} "
            f"(.tex bundles need an upstream LaTeX → PDF step)"
        )
    manuscript_dest = _copy_into(out_dir, "manuscript.pdf", bundle.manuscript_path, copy)
    claims_dest = _copy_into(out_dir, "claims.json", bundle.root / "claims.json", copy)
    # Anchors the loader read from the bundle's PDF anchors sidecar
    # (scitex_live_paper._pdf_anchors). claims.json itself is copied
    # unchanged, so they travel in a separate {claim_id: anchor} map that
    # viewer.js applies over any inline claim.anchor.
    anchors = dict(bundle.pdf_anchors)
    anchors_url = ""
    if anchors:
        (out_dir / "claim-anchors.json").write_text(
            json.dumps(anchors, indent=1), encoding="utf-8"
        )
        anchors_url = "claim-anchors.json"
    # The optional supplement travels the same way: its PDF and its own
    # {claim_id: anchor} map; viewer.js then shows a Main / Supplementary
    # switch. The one-file export embeds both (every data-*-url of the host).
    supplementary_pdf_url = supplementary_anchors_url = ""
    if bundle.supplementary_path is not None:
        _copy_into(out_dir, "supplementary.pdf", bundle.supplementary_path, copy)
        supplementary_pdf_url = "supplementary.pdf"
        if bundle.supplementary_anchors:
            (out_dir / "supplementary-anchors.json").write_text(
                json.dumps(dict(bundle.supplementary_anchors), indent=1),
                encoding="utf-8",
            )
            supplementary_anchors_url = "supplementary-anchors.json"

    # 3. Render the HTML template.
    env = _jinja_env()
    template = env.get_template("viewer.html.j2")
    _copy_into(out_dir, "assets/file-url-notice.js", _ASSETS_DIR / "file-url-notice.js")
    evidence = {}
    if review is not None:
        for name in _EVIDENCE_PANEL_ASSETS:
            _copy_into(out_dir, f"assets/{name}", _ASSETS_DIR / name)
        evidence = {
            "evidence": True,
            "claims_data": claims_data(review, figures),
            "citations_data": _citations(claims_dest),
            "support_css_url": "assets/support.css",
            "claim_panel_css_url": "assets/claim-panel.css",
            "graph_figure_js_url": "assets/graph-figure.js",
            "graph_layout_js_url": "assets/graph-layout.js",
            "paper_panel_js_url": "assets/paper-panel.js",
            "viewer_evidence_js_url": "assets/viewer-evidence-panel.js",
        }
    html = template.render(
        title=title or "Live Paper — Viewer",
        pdf_url="manuscript.pdf",
        claims_url="claims.json",
        anchors_url=anchors_url,
        supplementary_pdf_url=supplementary_pdf_url,
        supplementary_anchors_url=supplementary_anchors_url,
        pdfjs_url=f"./pdfjs/{_PDFJS_MAIN}",
        pdfjs_worker_url=f"assets/pdfjs/{_PDFJS_WORKER}",
        css_url="assets/viewer.css",
        js_url="assets/viewer.js",
        viewer_nav_js_url="assets/viewer-nav.js",
        file_url_notice_js_url="assets/file-url-notice.js",
        pdfjs_version=PDFJS_VERSION,
        record_day=bundle_day(bundle, review),
        tr=translator("en"),
        **evidence,
        **header_context(
            paper_version=resolve_paper_version(paper_version, bundle.paper_state, bundle.root),
            project_label=project_label,
        ),
    )
    viewer_html = out_dir / "viewer.html"
    viewer_html.write_text(html, encoding="utf-8")

    return ViewerArtifacts(
        viewer_html=viewer_html,
        manuscript_pdf=manuscript_dest,
        claims_json=claims_dest,
        css=css_dest,
        js=js_dest,
        pdfjs_main=pdfjs_main_dest,
        pdfjs_worker=pdfjs_worker_dest,
    )
