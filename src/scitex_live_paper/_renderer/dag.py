"""DAG navigator HTML renderer (issue #6).

Emits a standalone ``dag.html`` site page that renders the bundle's
``dag.mmd`` mermaid string with vendored mermaid, then wires click
handlers so Claim nodes open the matching claim panel via the same
``live-paper:claim`` event channel used by the PDF viewer (#4) and the
claims sidebar (#5).

Boundary
--------
The DAG structure and the node-class taxonomy are **owned upstream by
whoever produced** ``dag.mmd``. This renderer just paints what the
bundle's ``dag.mmd`` already encodes — it does not add, rewrite, or
normalise nodes. Per-claim minimal evidence graphs
(:func:`render_claim_graph`) are not drawn here at all: the page shows the
evidence provider's drawing (contract 1.4.0) and lays a control over each
node.
"""

from __future__ import annotations

import hashlib
import re
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ImportError as exc:  # pragma: no cover - defensive
    raise RuntimeError(
        "scitex-live-paper dag renderer requires Jinja2 — "
        "install the package (or `pip install jinja2`)"
    ) from exc

from scitex_live_paper._vendor import MERMAID_JS
from scitex_live_paper.bundle import Bundle
from scitex_live_paper.evidence import DECLARED, claim_drawing, failure_label, place_text

from .._paper_version import resolve_paper_version
from ._sdk_header import copy_sdk_header_assets, header_context
from ._figure_claims import figure_texts
from ._values import value_presentation
from ._words import translator

__all__ = [
    "MERMAID_VERSION",
    "DagArtifacts",
    "claim_graph_filename",
    "render_claim_graph",
    "render_dag",
    "render_html",
]

# Vendored mermaid UMD bundle version (see _django/static/live_paper/js/vendor/README.md).
MERMAID_VERSION = "10.9.4"

_RENDERER_DIR = Path(__file__).resolve().parent
_ASSETS_DIR = _RENDERER_DIR / "assets"
_TEMPLATES_DIR = _RENDERER_DIR / "templates"
_MERMAID_DIR = MERMAID_JS.parent  # the single packaged copy, shared with Django
_MERMAID_MAIN = MERMAID_JS.name
_DAG_CSS = _ASSETS_DIR / "dag.css"
_DAG_JS = _ASSETS_DIR / "dag.js"


@dataclass(frozen=True)
class DagArtifacts:
    """Paths of every artefact the DAG renderer wrote."""

    dag_html: Path
    css: Path
    js: Path
    mermaid_main: Path


def _jinja_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "htm", "xml", "j2"]),
        keep_trailing_newline=True,
    )
    env.filters["plain"] = plain_text
    return env


def _copy_into(out_dir: Path, rel_dest: str, source: Path) -> Path:
    dest = out_dir / rel_dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    return dest


def render_dag(
    bundle: Bundle,
    out_dir: str | Path,
    *,
    title: str | None = None,
    viewer_url: str = "viewer.html",
    claims_url: str = "claims.html",
    project_label: str | None = None,
    paper_version: Any = None,
) -> DagArtifacts:
    """Render the M1 DAG navigator page for *bundle* into *out_dir*.

    Parameters
    ----------
    bundle
        Loaded :class:`scitex_live_paper.bundle.Bundle`. Reads
        ``bundle.dag`` for the mermaid source and the provenance map
        for ``source_hash`` lookup on Source / Processing nodes.
    out_dir
        Output directory. Created if absent. Existing files are
        overwritten — the renderer is idempotent.
    title
        Optional page title; defaults to ``"Live Paper — DAG"``.
    viewer_url
        Used when click-through links jump to the PDF viewer.
    claims_url
        Used when click-through links jump to the claims sidebar.

    Returns
    -------
    DagArtifacts
        Resolved paths so the CLI (#7) can wire ``index.html``.
    """
    out_dir = Path(out_dir).expanduser().resolve()
    css_dest, js_dest, mermaid_dest = _copy_dag_assets(out_dir)

    # Provenance hash lookup: source_file -> source_hash. This lets the
    # DAG overlay show "script + hash" for Source / Processing nodes
    # without re-walking the provenance graph in JavaScript.
    provenance_map = _collect_source_hashes(bundle)

    env = _jinja_env()
    # The static site is in English.
    env.globals.update(language="en", tr=translator("en"))
    template = env.get_template("dag.html.j2")
    _copy_into(out_dir, "assets/file-url-notice.js", _ASSETS_DIR / "file-url-notice.js")
    html = template.render(
        title=title or "Live Paper — DAG",
        subtitle=None,
        claim=None,
        present_now=True,
        record_day=None,
        # mermaid expects the raw graph source; pass it through verbatim.
        # NB: the template wraps it in a <pre class="mermaid"> block which
        # mermaid.init() picks up on DOMContentLoaded.
        dag_source=bundle.dag or 'graph LR\n  empty["no dag.mmd in bundle"]',
        has_dag=bool(bundle.dag and bundle.dag.strip()),
        css_url="assets/dag.css",
        js_url="assets/dag.js",
        file_url_notice_js_url="assets/file-url-notice.js",
        graph_controls_url="assets/graph-controls.js",
        host_cover_url="assets/host-cover.js",
        mermaid_url=f"assets/mermaid/{_MERMAID_MAIN}",
        mermaid_version=MERMAID_VERSION,
        viewer_url=viewer_url,
        claims_url=claims_url,
        provenance_map=provenance_map,
        drawing=None,
        graph_nodes=[],
        **header_context(
            paper_version=resolve_paper_version(paper_version, bundle.paper_state, bundle.root),
            project_label=project_label),
    )
    dag_html = out_dir / "dag.html"
    dag_html.write_text(html, encoding="utf-8")

    return DagArtifacts(
        dag_html=dag_html,
        css=css_dest,
        js=js_dest,
        mermaid_main=mermaid_dest,
    )


def _copy_dag_assets(out_dir: Path) -> tuple[Path, Path, Path]:
    """Copy the DAG page's CSS / JS / vendored mermaid into *out_dir*."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "assets" / "mermaid").mkdir(parents=True, exist_ok=True)
    css_dest = _copy_into(out_dir, "assets/dag.css", _DAG_CSS)
    js_dest = _copy_into(out_dir, "assets/dag.js", _DAG_JS)
    _copy_into(out_dir, "assets/graph-controls.js", _ASSETS_DIR / "graph-controls.js")
    _copy_into(out_dir, "assets/host-cover.js", _ASSETS_DIR / "host-cover.js")
    _copy_into(out_dir, "assets/graph-figure.js", _ASSETS_DIR / "graph-figure.js")
    _copy_into(out_dir, "assets/graph-layout.js", _ASSETS_DIR / "graph-layout.js")
    # Canonical SDK AppHeader (header-parity): its CSS/JS travel with the
    # site so the component mounts over http(s). file:// keeps the static
    # fallback title line (module scripts don't run there — documented in
    # docs/dev-quickstart.md).
    copy_sdk_header_assets(out_dir)
    mermaid_dest = _copy_into(
        out_dir, f"assets/mermaid/{_MERMAID_MAIN}", _MERMAID_DIR / _MERMAID_MAIN
    )
    return css_dest, js_dest, mermaid_dest


# ---------------------------------------------------------------------------
# Per-claim minimal evidence graph (from the evidence provider)
# ---------------------------------------------------------------------------

_SAFE_ID = re.compile(r"[^A-Za-z0-9_.-]+")


def claim_graph_filename(claim_id: str) -> str:
    """Site-relative file name of a claim's minimal-graph page.

    Claim ids are author-chosen strings; the name keeps a readable slug and
    adds a short digest so two ids that slug alike never collide.
    """
    slug = _SAFE_ID.sub("-", claim_id).strip("-")[:48] or "claim"
    digest = hashlib.sha256(claim_id.encode("utf-8")).hexdigest()[:8]
    return f"claim-graph-{slug}-{digest}.html"


def _graph_nodes(graph: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """Each graph node as the page's overlay shows it (kind, text, hash, failure)."""
    nodes = []
    for node in (graph or {}).get("nodes") or []:
        script = node.get("script") if isinstance(node.get("script"), Mapping) else {}
        failure = (
            node.get("failure") if isinstance(node.get("failure"), Mapping) else None
        )
        nodes.append(
            {
                "id": node["id"],
                "kind": node["kind"],
                "text": script.get("file") or node["label"],
                "hash": script.get("hash") or node.get("hash"),
                "failure": failure_label(failure["kind"]) if failure else None,
            }
        )
    return nodes


def render_claim_graph(
    entry: Mapping[str, Any],
    out_dir: str | Path,
    *,
    viewer_url: str = "viewer.html",
    claims_url: str = "claims.html",
    paper_url: str | None = None,
    project_label: str | None = None,
    paper_version: Any = None,
    asset_url: Callable[[str], str] | None = None,
    renderer: Any | None = None,
    stated_display: str | None = None,
    language: str = "en",
) -> Path:
    """Render one claim's minimal evidence graph page (``claim-graph-*.html``).

    *entry* is the claim's review-packet entry
    (:func:`scitex_live_paper.evidence.build_review_packet`). The graph is
    shown, not drawn: the evidence provider's drawing (contract 1.4.0
    ``graph.rendering``), else one from *renderer* / the installed
    ``graph-render`` adapter, else a list of the graph's nodes.
    *stated_display* is the claim's value as the reader shows it elsewhere
    (the bundle's own claim, formatted); default: the report's stated value.
    *language* ("ja" or "en") is that of the page's own words.
    """
    out_dir = Path(out_dir).expanduser().resolve()
    _copy_dag_assets(out_dir)
    _copy_into(out_dir, "assets/support.css", _ASSETS_DIR / "support.css")
    claim_id = entry["claim_id"]
    figure = figure_texts([entry]).get(claim_id)
    if figure and not stated_display:
        stated_display = figure["name"]
    graph = entry.get("graph")
    drawing = claim_drawing(entry, renderer=renderer, on_demand=renderer is not None)
    summary = graph.get("summary") if graph else None

    template = _jinja_env().get_template("dag.html.j2")
    asset = asset_url if asset_url is not None else str
    tr = translator(language)
    html = template.render(
        verdict=verdict_text(entry, language),
        reason=reason_text(entry, language),
        language=language,
        tr=tr,
        title=(
            f"Live Paper — evidence graph for {claim_id}"
            if language != "ja"
            else "Live Paper — " + tr("Evidence graph of {name}", name=claim_id)
        ),
        subtitle=(
            f"Minimal evidence graph of claim {claim_id}"
            + (f" · {summary}" if summary else "")
            + (
                f" · drawn by {drawing['engine']}"
                if drawing and drawing["engine"]
                else ""
            )
        ),
        claim=entry,
        present_now="present" in entry,
        record_day=((entry.get("verification") or {}).get("checked_at") or "")[:10] or None,
        value={
            **value_presentation(entry),
            **({"stated_display": stated_display} if stated_display else {}),
        },
        # A figure claim states TeX (\ref{fig:...}): it reads as the figure's name.
        stated_text=stated_display if figure else entry.get("stated_text"),
        source_place=place_text((entry.get("source") or {}).get("locator")),
        support_css_url=asset("assets/support.css"),
        paper_url=paper_url,
        drawing=drawing,
        graph_nodes=_graph_nodes(graph),
        has_dag=False,
        css_url=asset("assets/dag.css"),
        js_url=asset("assets/dag.js"),
        file_url_notice_js_url=asset("assets/file-url-notice.js"),
        graph_controls_url=asset("assets/graph-controls.js"),
        host_cover_url=asset("assets/host-cover.js"),
        mermaid_url=None,
        graph_figure_url=asset("assets/graph-figure.js"),
        graph_layout_url=asset("assets/graph-layout.js"),
        # Without a drawing, the page draws the graph from its data.
        graph_data=None if drawing or not graph else {
            "nodes": graph.get("nodes") or [], "edges": graph.get("edges") or []},
        viewer_url=viewer_url,
        claims_url=claims_url,
        provenance_map={},
        **header_context(
            paper_version=resolve_paper_version(paper_version),
            project_label=project_label, asset_url=asset_url),
    )
    dest = out_dir / claim_graph_filename(claim_id)
    dest.write_text(html, encoding="utf-8")
    return dest


_PIPE_CODE = re.compile(r"\|([^|\n]+)\|")


def plain_text(text: Any) -> str:
    """Prose without the ``|code|`` fragments some providers write."""
    return " ".join(_PIPE_CODE.sub(r"\1", "" if text is None else str(text)).split())


def reason_text(entry: Mapping[str, Any], language: str = "en") -> str:
    """The provider's reason; in Japanese its own Japanese one, when it gives one."""
    worded = (entry.get("verification") or {}).get("reason") or {}
    japanese = plain_text(worded.get("ja")) if language == "ja" and entry.get("state") != DECLARED else ""
    return japanese or plain_text(entry.get("reason"))


def verdict_text(entry: Mapping[str, Any], language: str = "en") -> str:
    """The verdict as one sentence: ``✓ Supported by evidence: <reason>``."""
    label = str(entry.get("label") or entry.get("state") or "").strip()
    sentence = translator(language)(label[:1].upper() + label[1:].lower())
    reason = reason_text(entry, language)
    return " ".join(
        part
        for part in (entry.get("symbol"), sentence + (f": {reason}" if reason else ""))
        if part
    )


def _collect_source_hashes(bundle: Bundle) -> dict[str, str]:
    """Build a ``{source_file: source_hash}`` map from the bundle.

    Sources of truth, in order:
      1. The claims list — each claim already carries ``source_file`` +
         ``source_hash`` from the claim registry.
      2. The provenance graph — ``sessions[<sess>].files[<path>].hash``
         shape, if present. Lenient: missing branches are skipped.
    """
    out: dict[str, str] = {}
    for c in bundle.claims:
        if c.source_file and c.source_hash:
            out.setdefault(c.source_file, c.source_hash)

    sessions = bundle.provenance.get("sessions") if bundle.provenance else None
    if isinstance(sessions, dict):
        for _sid, sess in sessions.items():
            if not isinstance(sess, dict):
                continue
            files = sess.get("files")
            if not isinstance(files, dict):
                continue
            for path, meta in files.items():
                if not isinstance(meta, dict):
                    continue
                hsh = meta.get("hash")
                if isinstance(hsh, str) and path not in out:
                    out[path] = hsh
    return out


# ---------------------------------------------------------------------------
# Compat alias
# ---------------------------------------------------------------------------


def render_html(bundle: Bundle, out_dir: str | Path, **kwargs) -> DagArtifacts:
    """Alias of :func:`render_dag`.

    The PR #13 test scaffolding (issue #10) pinned ``render_html`` as
    the expected public callable for this module; keep it as a thin
    alias so the scaffolded contract continues to hold.
    """
    return render_dag(bundle, out_dir, **kwargs)
