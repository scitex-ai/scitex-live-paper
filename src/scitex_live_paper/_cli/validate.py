"""Validate command: fuller pre-flight check than info."""

from __future__ import annotations

try:
    import click
except ImportError as exc:  # pragma: no cover - defensive
    raise RuntimeError(
        "scitex-live-paper CLI requires click — install the package "
        "(or `pip install click>=8.0`)"
    ) from exc

import json

from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._pdf_anchors import pdf_anchor_issues
from scitex_live_paper._renderer._figures import FIGURE_MEDIA_TYPES
from scitex_live_paper.evidence.citations import (
    CITATION_REPORT_SUFFIX,
    citation_report_issues,
    citation_report_names,
    stream_sha256,
)

from .spec import spec_command_kwargs

__all__ = [
    "_KNOWN_CLAIM_STATUSES",
    "_looks_hex",
    "_validate_bundle",
    "register",
    "validate_cmd",
]


# The status strings carried in claims.json (palette v1.3;
# ``unsourced`` added in claims.json 1.4).
# Used by `validate` to flag claims whose status isn't a
# recognised lifecycle value (a common operator footgun: a hand-edit
# typo like ``"verfied"``). Legacy "partial" never reaches this check —
# ``bundle.load()`` normalizes it to "suspect" at ingest. ``not_found``
# is a lookup verdict, never a resting claims.json status, so it is
# deliberately absent.
#
# ``unsourced`` IS a resting status and so belongs here. It renders in
# the amber/suspect colour, but that fold happens purely in the colour
# layer — the status string itself stays "unsourced" everywhere,
# including in this validation set. Normalizing it to "suspect" at
# ingest (the way "partial" is) would be wrong: "partial" was a rename
# with no surviving concept, whereas "unsourced" is a distinct state
# the operator still needs to read.
_KNOWN_CLAIM_STATUSES = frozenset(
    {
        "registered",
        "verified",
        "suspect",
        "mismatch",
        "missing",
        "unsourced",
    }
)


@click.command(
    "validate",
    **spec_command_kwargs(
        summary="Run a fuller pre-flight check than info.",
        description=(
            "On top of bundle.load()'s syntactic checks, validate runs "
            "claim integrity (duplicate claim_ids, known lifecycle "
            "statuses, hex-shaped source_hashes, a figz/ image for every "
            "figure_id) and PaperState sanity "
            "(accepted/published stages need a pinned_commit), and checks "
            "the optional PDF anchors and citation-verification.json "
            "sidecars against the contract when present. Reports "
            "every issue as <file>: <reason>; exits 0 on clean, non-zero "
            "(issue count) otherwise.",
        ),
        examples=(
            ("{prog} validate bundle/", "Check before render or serve."),
            (
                "{prog} validate bundle/; echo $?",
                "Count issues via the exit code.",
            ),
        ),
    ),
)
@click.argument(
    "bundle_path",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, resolve_path=True),
)
def validate_cmd(bundle_path: str) -> None:
    """Run a fuller pre-flight check than ``info``.

    On top of ``bundle.load()``'s syntactic checks, ``validate`` runs:

    - **Claim integrity**: no duplicate ``claim_id``s, every
      ``status`` string is a known claims.json lifecycle value, every
      ``source_hash`` looks hex-shaped, every ``figure_id`` has its
      image in ``figz/`` (``<figure_id>.svg``, ``.png``, ``.jpg`` or
      ``.jpeg``).
    - **PaperState sanity**: ``accepted`` / ``published`` stages
      without a ``pinned_commit`` are flagged (badge would show but
      re-verify would be ungated).

    Reports every issue with a clear "<file>: <reason>" line. Exits 0
    on clean, non-zero (count of issues) otherwise. Use this BEFORE
    ``render`` or ``serve`` against an unfamiliar bundle.
    """
    try:
        bundle = bundle_module.load(bundle_path)
    except bundle_module.BundleError as exc:
        # The load itself failed — surface as a ClickException so the
        # exit code is non-zero with no traceback.
        raise click.ClickException(str(exc)) from exc

    issues = _validate_bundle(bundle)

    if not issues:
        click.echo(f"ok: {bundle_path} (no issues found)")
        return

    for issue in issues:
        click.echo(f"warn: {issue}")
    click.echo(f"\n{len(issues)} issue{'' if len(issues) == 1 else 's'} found")

    # Non-zero exit signalling the count, capped at 125 (POSIX
    # convention: exit codes above 125 reserve for shell-level errors).
    raise click.exceptions.Exit(code=min(len(issues), 125))


def _validate_bundle(bundle: bundle_module.Bundle) -> list[str]:
    """Run every check and return a list of "<file>: <reason>" strings."""
    issues: list[str] = []

    seen_ids: set[str] = set()
    for claim in bundle.claims:
        if claim.claim_id in seen_ids:
            issues.append(
                f"claims.json: duplicate claim_id {claim.claim_id!r} "
                f"(file_path={claim.file_path!r})"
            )
        else:
            seen_ids.add(claim.claim_id)

        if claim.status not in _KNOWN_CLAIM_STATUSES:
            issues.append(
                f"claims.json: claim {claim.claim_id!r} has unknown status "
                f"{claim.status!r} (expected one of "
                f"{sorted(_KNOWN_CLAIM_STATUSES)!r})"
            )

        if claim.source_hash is not None and not _looks_hex(claim.source_hash):
            issues.append(
                f"claims.json: claim {claim.claim_id!r} source_hash "
                f"{claim.source_hash!r} doesn't look hex-shaped"
            )

    issues.extend(_figure_blob_issues(bundle))

    ps = bundle.paper_state
    if ps.stage in {"accepted", "published"} and not ps.pinned_commit:
        issues.append(
            f"state.yaml: stage is {ps.stage!r} but no pinned_commit set — "
            "verification badge will show but re-verify is ungated"
        )

    issues.extend(pdf_anchor_issues(bundle.root, bundle.manuscript_path))
    issues.extend(_citation_issues(bundle))
    issues.extend(_supplementary_issues(bundle))
    return issues


def _supplementary_issues(bundle: bundle_module.Bundle) -> list[str]:
    """The optional supplement: its anchors and citation report, or orphans.

    A bundle without ``supplementary.pdf`` and without its sidecars has no
    issue here. With the PDF, its sidecars are checked as the manuscript's are
    (without legacy names). Without it, a supplement sidecar has nothing to
    describe and is reported, as is a ``supplementary.pdf`` that is a link
    or not a regular file (the loader ignores it).
    """
    name = bundle_module.SUPPLEMENTARY_FILENAME
    sidecars = [name + "-anchors.json", name + CITATION_REPORT_SUFFIX]
    supplementary = bundle.supplementary_path
    if supplementary is None:
        issues = []
        path = bundle.root / name
        if path.exists() or path.is_symlink():
            issues.append(f"{name}: not a regular file inside the bundle (ignored)")
        issues.extend(
            f"{sidecar}: present but the bundle has no usable {name} (ignored)"
            for sidecar in sidecars
            if (bundle.root / sidecar).exists()
        )
        return issues
    issues = pdf_anchor_issues(bundle.root, supplementary, legacy=False)
    if bundle.supplementary_anchors_path is None and not issues:
        issues.append(
            f"{name}: no {sidecars[0]} — its claims have no marks in the supplement"
        )
    return [*issues, *_report_issues(bundle.root / sidecars[1], supplementary)]


def _figure_blob_issues(bundle: bundle_module.Bundle) -> list[str]:
    """Claims whose ``figure_id`` has no image in ``figz/``.

    The figure port serves ``figz/<figure_id>`` with one of the suffixes in
    ``FIGURE_MEDIA_TYPES``; a claim naming a figure with none shows "Figure unavailable" in the reader.
    That happens when a bundle builder names the copies after something
    other than the ``figure_id`` it wrote into ``claims.json`` (for example
    the manuscript's renamed media copy instead of the claim's source).
    """
    figz = bundle.root / "figz"
    issues = []
    for claim in bundle.claims:
        figure_id = claim.extras.get("figure_id")
        if not figure_id or not isinstance(figure_id, str):
            continue
        if any(
            (figz / f"{figure_id}{suffix}").is_file()
            and not (figz / f"{figure_id}{suffix}").is_symlink()
            for suffix in FIGURE_MEDIA_TYPES
        ):
            continue
        names = " or ".join(f"{figure_id}{s}" for s in FIGURE_MEDIA_TYPES)
        issues.append(
            f"figz: claim {claim.claim_id!r} names figure_id {figure_id!r} "
            f"but figz/ has no {names}"
        )
    return issues


def _citation_issues(bundle: bundle_module.Bundle) -> list[str]:
    """The manuscript's citation report contract violations (absent → none).

    Both the writer's ``manuscript.pdf-citation-verification.json`` and the
    legacy ``citation-verification.json`` are checked when present.
    """
    issues = []
    for name in citation_report_names(bundle.manuscript_path.name):
        issues.extend(_report_issues(bundle.root / name, bundle.manuscript_path))
    return issues


def _report_issues(report_path, pdf) -> list[str]:
    """Contract violations of the citation report at *report_path* for *pdf*."""
    if not report_path.is_file():
        return []
    name = report_path.name
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{name}: not readable JSON ({exc})"]
    digest = None
    if pdf.suffix.lower() == ".pdf":
        with pdf.open("rb") as stream:
            digest = stream_sha256(stream)
    return [
        f"{name}: {issue}" for issue in citation_report_issues(report, digest, pdf.name)
    ]


def _looks_hex(value: str) -> bool:
    """Return True iff `value` is a non-empty string of hex chars."""
    if not value:
        return False
    return all(c in "0123456789abcdefABCDEF" for c in value)


def register(group) -> None:
    """Attach the ``validate`` command to ``group``."""
    group.add_command(validate_cmd)
