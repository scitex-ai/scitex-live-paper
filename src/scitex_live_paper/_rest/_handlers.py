#!/usr/bin/env python3
"""Handlers of the Live Paper Web API (read-only views of a project's bundle).

Each handler receives an ``ApiCall`` whose ``project`` is the host's
authorized ``ProjectAccess``; the bundle is located with
:func:`scitex_live_paper.bundle.project_bundle_dir` and every member read
must resolve inside the project and must not be a symbolic link (the same
containment the mounted viewer applies).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from scitex_sdk.app.api_exec import ApiPage, ApiProblem

from ..bundle import Bundle, BundleError, BundleMissingError, load
from ..project_bundle import BUNDLE_MEMBERS, project_bundle_dir


def _inside(root: Path, path: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root)
    except OSError:
        return False


def _bundle(call) -> Bundle | None:
    """The project's bundle, ``None`` when it has none. ``ApiProblem`` on a
    bundle that escapes the project or does not parse."""
    root = Path(call.project.root).resolve()
    directory = project_bundle_dir(root)
    if directory is None:
        return None
    if directory.is_symlink() or not _inside(root, directory):
        raise ApiProblem(
            403,
            "live-paper.bundle_outside_project",
            "The paper bundle is outside the project",
        )
    for name in BUNDLE_MEMBERS:
        member = directory / name
        if member.is_symlink() or (member.exists() and not _inside(root, member)):
            raise ApiProblem(
                403,
                "live-paper.bundle_outside_project",
                f"Bundle member {name} is a link or outside the project",
            )
    figures = directory / "figz"
    if figures.is_dir() and any(p.is_symlink() for p in figures.rglob("*")):
        raise ApiProblem(
            403,
            "live-paper.bundle_outside_project",
            "Bundle figures must not contain links",
        )
    try:
        return load(directory)
    except BundleMissingError:
        return None
    except BundleError as exc:
        raise ApiProblem(422, "live-paper.invalid_bundle", str(exc)) from None


def _required(call) -> Bundle:
    bundle = _bundle(call)
    if bundle is None:
        raise ApiProblem(
            404,
            "live-paper.paper_not_found",
            "The project has no Live Paper bundle yet; compile its manuscript first",
        )
    return bundle


def _page(claim) -> int | None:
    anchor = claim.extras.get("anchor")
    page = anchor.get("page") if isinstance(anchor, dict) else None
    return page if isinstance(page, int) else None


def _claim_row(claim) -> dict:
    return {
        "id": claim.claim_id,
        "label": claim.label,
        "value": claim.claim_value,
        "type": claim.claim_type,
        "status": claim.status,
        "file_path": claim.file_path,
        "line_number": claim.line_number,
        "source_file": claim.source_file,
        "page": _page(claim),
        "verified_at": claim.verified_at,
    }


def _paper_row(bundle: Bundle, root: Path) -> dict:
    state = bundle.paper_state
    proof = bundle.self_proof
    return {
        "id": str(bundle.root.relative_to(root)) or ".",
        "manuscript": bundle.manuscript_path.name,
        "claim_count": len(bundle.claims),
        "claims_by_status": dict(
            sorted(Counter(c.status for c in bundle.claims).items())
        ),
        "schema": bundle.schema_version,
        "stage": state.stage,
        "version": state.version,
        "doi": state.doi,
        "built_at": state.built_at,
        "dag_present": bool(bundle.dag.strip()),
        "self_proof": proof.to_dict() if proof is not None else None,
    }


def list_papers(call):
    bundle = _bundle(call)
    root = Path(call.project.root).resolve()
    rows = [] if bundle is None else [_paper_row(bundle, root)]
    page = rows[call.offset : call.offset + call.limit]
    return ApiPage(page, has_more=call.offset + len(page) < len(rows), total=len(rows))


def list_claims(call):
    bundle = _required(call)
    status = (call.params.get("status") or "").strip()
    query = (call.params.get("q") or "").strip().lower()
    claims = [
        c
        for c in bundle.claims
        if (not status or c.status == status)
        and (
            not query
            or query in f"{c.claim_id} {c.label} {c.source_file or ''}".lower()
        )
    ]
    page = claims[call.offset : call.offset + call.limit]
    return ApiPage(
        [_claim_row(c) for c in page],
        has_more=call.offset + len(page) < len(claims),
        total=len(claims),
    )


def get_claim(call):
    bundle = _required(call)
    claim = next((c for c in bundle.claims if c.claim_id == call.id), None)
    if claim is None:
        raise ApiProblem(
            404, "live-paper.claim_not_found", "No such claim in this paper"
        )
    anchor = claim.extras.get("anchor")
    metadata = claim.extras.get("metadata")
    return {
        **_claim_row(claim),
        "source_session": claim.source_session,
        "source_hash": claim.source_hash,
        "registered_at": claim.registered_at,
        "producing_script": bundle.producing_script(claim),
        "anchor": dict(anchor) if isinstance(anchor, dict) else None,
        "metadata": dict(metadata) if isinstance(metadata, dict) else None,
    }


# EOF
