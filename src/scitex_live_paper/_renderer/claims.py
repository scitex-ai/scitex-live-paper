"""Claims sidebar HTML renderer (issue #5).

Emits a standalone ``claims.html`` site page that lists every claim from
the bundle's ``claims.json`` with its status colour, plus an expandable
per-claim panel showing status / hash / producing-script link / disabled
"Re-verify" stub (the live verify lands in M2).

With a review packet (an evidence provider was given) the page opens with
the **Needs inspection** list, then the supported claims, and each row
carries its evidence state and reason (see ``scitex_live_paper.evidence``).

Boundary
--------
The status vocabulary is **owned upstream by the claim registry** that
wrote ``claims.json``. This module deliberately does *not* hard-code a
parallel enum: it labels each row with the status string as written
(``verified`` / ``stale`` / ``failed`` / ``registered`` / ...) and lets the
CSS look the colour up via ``data-status="<value>"``. If a new status
appears, only the CSS needs a new selector — no Python change here.
"""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ImportError as exc:  # pragma: no cover - defensive
    raise RuntimeError(
        "scitex-live-paper claims renderer requires Jinja2 — "
        "install the package (or `pip install jinja2`)"
    ) from exc

from scitex_live_paper.bundle import Bundle, Claim
from scitex_live_paper.evidence import SYMBOLS, iter_entries

from .._paper_version import resolve_paper_version
from ..evidence._present_packet import bundle_day
from ._sdk_header import copy_sdk_header_assets, header_context
from ._words import translator

__all__ = [
    "ClaimsArtifacts",
    "render_claims_sidebar",
    "render_html",
]

_RENDERER_DIR = Path(__file__).resolve().parent
_ASSETS_DIR = _RENDERER_DIR / "assets"
_TEMPLATES_DIR = _RENDERER_DIR / "templates"
_CLAIMS_CSS = _ASSETS_DIR / "claims.css"
_CLAIMS_JS = _ASSETS_DIR / "claims.js"


@dataclass(frozen=True)
class ClaimsArtifacts:
    """Paths of every artefact the claims renderer wrote."""

    claims_html: Path
    css: Path
    js: Path


def _jinja_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "htm", "xml", "j2"]),  # the template ends in .j2
        keep_trailing_newline=True,
    )


def _claim_short_label(claim: Claim) -> str:
    """Pick a short, render-friendly label for the sidebar row.

    Falls back through Claim.label (what the number is + its value, or
    claim_value) → file_path:line → claim_id so the row is never empty even
    on a sparsely-populated claim.
    """
    label = claim.label
    if claim.claim_value or label != claim.claim_id:
        # Trim long values so the sidebar list stays scannable; the full
        # value lives in the expanded per-claim panel.
        value = str(label).strip().splitlines()[0]
        return value[:80] + ("…" if len(value) > 80 else "")
    if claim.line_number is not None:
        return f"{claim.file_path}:{claim.line_number}"
    return claim.file_path or claim.claim_id


def _copy_into(out_dir: Path, rel_dest: str, source: Path) -> Path:
    dest = out_dir / rel_dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    return dest


def _time_text(iso: str | None) -> str:
    """A recorded time as read without a script, its zone named: "2026-12-24 15:12 UTC"."""
    try:
        at = datetime.fromisoformat(iso or "")
    except ValueError:
        return iso or ""
    if len(iso) <= len("2026-12-24"):
        return iso
    zone = at.tzname()
    return f"{at:%Y-%m-%d %H:%M}" + (f" {zone}" if zone else "")


def render_claims_sidebar(
    bundle: Bundle,
    out_dir: str | Path,
    *,
    title: str | None = None,
    viewer_url: str = "viewer.html",
    project_label: str | None = None,
    paper_version: Any = None,
    review: Mapping[str, Any] | None = None,
    paper_url: str | None = None,
) -> ClaimsArtifacts:
    """Render the M1 claims sidebar page for *bundle* into *out_dir*.

    Parameters
    ----------
    bundle
        Loaded :class:`scitex_live_paper.bundle.Bundle`.
    out_dir
        Output directory. Created if absent. Existing files at the
        canonical paths are overwritten — the renderer is idempotent.
    title
        Optional page title; defaults to ``"Live Paper — Claims"``.
    review
        Optional reviewer packet (``scitex_live_paper.evidence.build_review_packet``).
        When given, the page opens with the needs-inspection list, then the
        supported claims, and every row carries its evidence state. Rows are
        rendered from this packet only, so page and packet cannot disagree.
    paper_url
        Optional link to the highlighted-paper page.
    viewer_url
        URL of the viewer page (default ``"viewer.html"`` for the
        sibling-page layout the CLI emits — issue #7). Used to build
        click-to-jump links from sidebar rows.

    Returns
    -------
    ClaimsArtifacts
        Resolved paths so the CLI can wire ``index.html`` without
        re-deriving them.
    """
    out_dir = Path(out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "assets").mkdir(exist_ok=True)

    css_dest = _copy_into(out_dir, "assets/claims.css", _CLAIMS_CSS)
    js_dest = _copy_into(out_dir, "assets/claims.js", _CLAIMS_JS)
    # Canonical SDK AppHeader (header-parity): its CSS/JS travel with the
    # site so the component mounts over http(s). file:// keeps the static
    # fallback title line (module scripts don't run there — documented in
    # docs/dev-quickstart.md).
    copy_sdk_header_assets(out_dir)
    if review is not None:
        _copy_into(out_dir, "assets/support.css", _ASSETS_DIR / "support.css")

    # Pre-shape claims for the template. We DO NOT redefine status;
    # we pass the raw status string through as data-status so the
    # CSS palette (one selector per status) is the only place colours live.
    rows = [
        {
            "claim_id": c.claim_id,
            "status": c.status or "registered",
            "label": _claim_short_label(c),
            "file_path": c.file_path,
            "line_number": c.line_number,
            "claim_type": c.claim_type,
            "claim_value": c.claim_value or "",
            "source_session": c.source_session or "",
            "source_file": c.source_file or "",
            "producing_script": bundle.producing_script(c) or "",
            "source_hash": c.source_hash or "",
            "registered_at": c.registered_at or "",
            "verified_at": c.verified_at or "",
            "registered_text": _time_text(c.registered_at),
            "verified_text": _time_text(c.verified_at),
            "gone": c.in_text is False,
        }
        for c in bundle.claims
    ]

    env = _jinja_env()
    template = env.get_template("claims.html.j2")
    _copy_into(out_dir, "assets/file-url-notice.js", _ASSETS_DIR / "file-url-notice.js")
    html = template.render(
        title=title or "Live Paper — Claims",
        claims=rows,
        viewer_url=viewer_url,
        css_url="assets/claims.css",
        js_url="assets/claims.js",
        file_url_notice_js_url="assets/file-url-notice.js",
        total_claims=sum(not row["gone"] for row in rows),
        review=review,
        record_day=bundle_day(bundle, review),
        tr=translator("en"),
        paper_url=paper_url,
        symbols=SYMBOLS,
        support_by_id=(
            {e["claim_id"]: e for e in iter_entries(review)} if review else None
        ),
        support_css_url="assets/support.css" if review is not None else None,
        **header_context(
            paper_version=resolve_paper_version(paper_version, bundle.paper_state, bundle.root),
            project_label=project_label),
    )
    claims_html = out_dir / "claims.html"
    claims_html.write_text(html, encoding="utf-8")

    return ClaimsArtifacts(
        claims_html=claims_html,
        css=css_dest,
        js=js_dest,
    )


# ---------------------------------------------------------------------------
# Compat alias
# ---------------------------------------------------------------------------


def render_html(bundle: Bundle, out_dir: str | Path, **kwargs) -> ClaimsArtifacts:
    """Alias of :func:`render_claims_sidebar`.

    The PR #13 test scaffolding (issue #10) pinned ``render_html`` as the
    expected public callable for this module; keep it as a thin alias so
    the scaffolded contract continues to hold and downstream callers can
    pick whichever name they prefer.
    """
    return render_claims_sidebar(bundle, out_dir, **kwargs)
