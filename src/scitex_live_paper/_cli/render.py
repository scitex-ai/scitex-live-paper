"""Render command: emit a self-contained static site from a bundle."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import click
except ImportError as exc:  # pragma: no cover - defensive
    raise RuntimeError(
        "scitex-live-paper CLI requires click — install the package "
        "(or `pip install click>=8.0`)"
    ) from exc

from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.claims import render_claims_sidebar
from scitex_live_paper._renderer.dag import render_dag
from scitex_live_paper._renderer.evidence_site import (
    EvidenceError,
    render_evidence_pages,
    resolve_evidence_report,
)
from scitex_live_paper._renderer.index import render_index
from scitex_live_paper._renderer.single_file import pack_page, pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

from .evidence_options import evidence_options
from .spec import spec_command_kwargs

__all__ = ["RenderResult", "register", "render_cmd", "render_site"]


@dataclass(frozen=True)
class RenderResult:
    """Resolved paths of the four pages the site emits.

    The vendored asset paths are intentionally NOT part of the contract
    — callers should look up ``out_dir / "assets" / ...`` if needed.
    """

    out_dir: Path
    index_html: Path
    viewer_html: Path
    claims_html: Path
    dag_html: Path
    #: Present only when an evidence provider/report was given.
    paper_html: Path | None = None
    review_json: Path | None = None
    #: Present only when ``single_file`` was asked for.
    single_file: Path | None = None
    #: Present only when ``single_file_viewer`` was asked for.
    single_file_viewer: Path | None = None


def render_site(
    bundle_path: str | Path,
    out_dir: str | Path,
    *,
    title: str | None = None,
    project_label: str | None = None,
    evidence_report: str | Path | None = None,
    evidence_provider: str | None = None,
    evidence_root: str | Path | None = None,
    single_file: str | Path | None = None,
    single_file_viewer: str | Path | None = None,
    paper_version: Any = None,
) -> RenderResult:
    """Render a bundle directory into a self-contained static site.

    Parameters
    ----------
    bundle_path
        Path to the accepted manuscript bundle directory (see
        :mod:`scitex_live_paper.bundle` for the expected layout).
    out_dir
        Output directory. Created if absent. Existing pages are
        overwritten — the render is idempotent.
    title
        Optional shared page title; defaults to ``"Live Paper"`` for the
        landing page and ``"Live Paper — <surface>"`` for the others.
    project_label
        Optional project name shown as static text in the SDK header's
        project slot (static export has no project provider).
    evidence_report
        Path of an evidence report (contract
        ``scitex-live-paper.evidence-report`` v1) a provider produced.
    evidence_provider, evidence_root
        Name of an installed evidence provider (entry point, port
        ``evidence``) and the project root it assesses. Giving only
        *evidence_root* selects the single installed provider. With none of
        the three, claims render without an evidence state.
    single_file
        Also write the annotated manuscript page, with its styles, scripts,
        images and claim data inlined, as this ONE html file: it opens by
        double-click (file://), offline, with no server. Needs the evidence
        page, so an evidence report, provider or root must be given.
    single_file_viewer
        Also write the PDF viewer page as this ONE html file, with the
        manuscript PDF, the claims, PDF.js and its worker embedded, so it
        opens by double-click (file://), offline. Opt-in: the file is about
        the PDF's size plus 2 MB. Needs no evidence options.
    paper_version
        The paper's version record (``paper-version/2``) when the caller
        knows it (a host reading the paper's repository). Without it every
        page shows the bundle's ``state.yaml`` version, or "version unknown".

    Returns
    -------
    RenderResult
        Resolved paths of the four emitted pages.
    """
    loaded = bundle_module.load(bundle_path)
    out_dir = Path(out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    report = resolve_evidence_report(
        loaded,
        report_path=evidence_report,
        provider=evidence_provider,
        project_root=evidence_root,
    )
    evidence = (
        render_evidence_pages(
            report,
            out_dir,
            bundle=loaded,
            project_label=project_label,
            text_root=evidence_root,
            paper_version=paper_version,
        )
        if report is not None
        else None
    )

    viewer = render_viewer(
        loaded,
        out_dir,
        title=title or "Live Paper — Viewer",
        project_label=project_label,
        paper_version=paper_version,
        review=evidence.packet if evidence else None,
        figures=evidence.figures if evidence else None,
    )
    claims = render_claims_sidebar(
        loaded,
        out_dir,
        title=title or "Live Paper — Claims",
        project_label=project_label,
        paper_version=paper_version,
        review=evidence.packet if evidence else None,
        paper_url=evidence.paper_url if evidence else None,
    )
    dag = render_dag(
        loaded,
        out_dir,
        title=title or "Live Paper — DAG",
        project_label=project_label,
        paper_version=paper_version,
    )
    packed = None
    if single_file is not None:
        if evidence is None or evidence.paper_html is None:
            raise EvidenceError(
                "--single-file packs the annotated manuscript page (paper.html), "
                "which needs an evidence report or provider and the manuscript "
                "sources (--evidence-report / --evidence-root)"
            )
        packed = pack_page(evidence.paper_html, single_file).path
    packed_viewer = (
        pack_viewer(viewer.viewer_html, single_file_viewer).path
        if single_file_viewer is not None
        else None
    )
    index = render_index(
        loaded,
        out_dir,
        title=title,
        project_label=project_label,
        paper_version=paper_version,
        review=evidence.packet if evidence else None,
        paper_url=evidence.paper_url if evidence else None,
    )

    return RenderResult(
        out_dir=out_dir,
        index_html=index.index_html,
        viewer_html=viewer.viewer_html,
        claims_html=claims.claims_html,
        dag_html=dag.dag_html,
        paper_html=evidence.paper_html if evidence else None,
        review_json=evidence.review_json if evidence else None,
        single_file=packed,
        single_file_viewer=packed_viewer,
    )


@click.command(
    "render",
    **spec_command_kwargs(
        summary="Render a bundle into a self-contained static site.",
        description=(
            "Loads the accepted manuscript bundle and emits viewer + "
            "claims + DAG + landing page plus vendored assets under "
            "--out. Existing pages are overwritten — the render is "
            "idempotent.",
        ),
        examples=(
            ("{prog} render bundle/ --out site/", "Render into site/."),
            (
                "{prog} render bundle/ --out site/ --title 'My Paper'",
                "Render with a shared page title.",
            ),
        ),
    ),
)
@click.argument(
    "bundle_path",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, resolve_path=True),
)
@click.option(
    "--out",
    "out_dir",
    required=True,
    type=click.Path(file_okay=False, dir_okay=True, resolve_path=True),
    help="Output directory for the generated static site.",
)
@click.option(
    "--title",
    default=None,
    help="Optional shared page title (defaults to 'Live Paper').",
)
@click.option(
    "--project-label",
    "project_label",
    default=None,
    help="Optional project name shown as static text in the SDK header "
    "project slot (static export has no project provider).",
)
@click.option(
    "--single-file",
    "single_file",
    default=None,
    type=click.Path(dir_okay=False, resolve_path=True),
    help="Also write the annotated manuscript page as ONE self-contained "
    "html file (opens by double-click, offline). Needs the evidence options.",
)
@click.option(
    "--single-file-viewer",
    "single_file_viewer",
    default=None,
    type=click.Path(dir_okay=False, resolve_path=True),
    help="Also write the PDF viewer page as ONE self-contained html file "
    "with the PDF and PDF.js embedded (opens by double-click, offline). "
    "Opt-in: about the PDF's size plus 2 MB.",
)
@evidence_options
def render_cmd(
    bundle_path: str,
    out_dir: str,
    title: str | None,
    project_label: str | None,
    evidence_report: str | None,
    evidence_provider: str | None,
    evidence_root: str | None,
    single_file: str | None,
    single_file_viewer: str | None,
) -> None:
    """Render BUNDLE_PATH into a self-contained static site under --out."""
    try:
        result = render_site(
            bundle_path,
            out_dir,
            title=title,
            project_label=project_label,
            evidence_report=evidence_report,
            evidence_provider=evidence_provider,
            evidence_root=evidence_root,
            single_file=single_file,
            single_file_viewer=single_file_viewer,
        )
    except (bundle_module.BundleError, EvidenceError) as exc:
        # Surface bundle-layout / evidence-contract errors cleanly.
        raise click.ClickException(str(exc)) from exc

    click.echo(f"rendered → {result.out_dir}")
    click.echo(f"  index    : {result.index_html.relative_to(result.out_dir)}")
    click.echo(f"  viewer   : {result.viewer_html.relative_to(result.out_dir)}")
    click.echo(f"  claims   : {result.claims_html.relative_to(result.out_dir)}")
    click.echo(f"  dag      : {result.dag_html.relative_to(result.out_dir)}")
    if result.paper_html is not None:
        click.echo(f"  paper    : {result.paper_html.relative_to(result.out_dir)}")
    if result.review_json is not None:
        click.echo(f"  review   : {result.review_json.relative_to(result.out_dir)}")
    if result.single_file is not None:
        click.echo(f"  single   : {result.single_file} (one file, opens offline)")
    if result.single_file_viewer is not None:
        size_mb = result.single_file_viewer.stat().st_size / 1e6
        click.echo(
            f"  viewer1  : {result.single_file_viewer} "
            f"(one file, opens offline, {size_mb:.1f} MB)"
        )


def register(group) -> None:
    """Attach the ``render`` command to ``group``."""
    group.add_command(render_cmd)
