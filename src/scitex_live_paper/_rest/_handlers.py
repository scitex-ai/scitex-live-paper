#!/usr/bin/env python3
"""Handlers of the Live Paper Web API over a project's bundle.

Each handler receives an ``ApiCall`` whose ``project`` is the host's
authorized ``ProjectAccess``; the bundle is located with
:func:`scitex_live_paper.project_bundle.project_bundle_dir` and every member
read must resolve inside the project and must not be a symbolic link (the
same containment the mounted viewer applies). Only :func:`create_comment`
writes, and only the bundle's comment sidecar.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from functools import wraps
from pathlib import Path

from scitex_sdk.app.api_exec import ApiPage, ApiProblem

from .._comments import (
    COMMENTS_FILENAME,
    append_comment,
    encoded_size,
    new_comment,
    read_comments,
    validate_comment,
)
from .._coverage._in_text import claims_in_text
from .._self_proof import SELF_PROOF_FILENAME
from .._files._project_access import (
    GUEST_PAPER_UNAVAILABLE,
    article_file_scope,
    checks_project_files,
    may_read_file,
    open_article_file,
)
from .._files._project_folder import open_project_folder
from ..bundle import (
    SUPPLEMENTARY_ANCHOR,
    SUPPLEMENTARY_FILENAME,
    Bundle,
    BundleError,
    BundleMissingError,
    load,
)
from ..evidence.citations import CITATION_REPORT, CITATION_REPORT_SUFFIX
from ..project_bundle import BUNDLE_MEMBERS, project_bundle_dir

#: The evidence report an evidence provider writes into the bundle.
EVIDENCE_REPORT = "evidence-report.json"
#: The compiled-HTML artifact the viewer's HTML tab reads.
COMPILED_PAPER = "manuscript-html.json"
#: Largest evidence report read (bytes), as the viewer.
MAX_REPORT_BYTES = 16_777_216
#: ``papers.download`` single-file formats: member name and content type.
FILE_FORMATS = {
    "pdf": ("manuscript.pdf", "application/pdf"),
    "tex": ("manuscript.tex", "application/x-tex"),
    "claims": ("claims.json", "application/json"),
}
#: Files of a bundle archive besides ``BUNDLE_MEMBERS`` (each only if present).
ARCHIVE_EXTRAS = (
    EVIDENCE_REPORT,
    SELF_PROOF_FILENAME,
    COMPILED_PAPER,
    CITATION_REPORT,
    COMMENTS_FILENAME,
    # The PDFs' sidecars (claim positions, citation verdicts) and the
    # optional supplement with its own.
    "manuscript.pdf-anchors.json",
    "pdf-anchors.json",
    "manuscript.pdf" + CITATION_REPORT_SUFFIX,
    SUPPLEMENTARY_FILENAME,
    SUPPLEMENTARY_FILENAME + "-anchors.json",
    SUPPLEMENTARY_FILENAME + CITATION_REPORT_SUFFIX,
)


def _inside(root: Path, path: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root)
    except OSError:
        return False


def _outside(detail: str) -> ApiProblem:
    return ApiProblem(403, "live-paper.bundle_outside_project", detail)


def _project_files(handler):
    """Use the SDK's authorized project for REST and MCP calls."""

    @wraps(handler)
    def scoped(call):
        with article_file_scope(call.request, access=call.project):
            return handler(call)

    return scoped


def _bundle_state(call):
    """The project's bundle, ``None`` when it has none. ``ApiProblem`` on a
    bundle that escapes the project or does not parse."""
    root = Path(call.project.root).resolve()
    directory = project_bundle_dir(root)
    if directory is None:
        return None
    if directory.is_symlink() or not _inside(root, directory):
        raise _outside("The paper bundle is outside the project")
    for name in (*BUNDLE_MEMBERS, *ARCHIVE_EXTRAS):
        member = directory / name
        if member.is_symlink() or (member.exists() and not _inside(root, member)):
            raise _outside(f"Bundle member {name} is a link or outside the project")
    figures = directory / "figz"
    if figures.is_dir() and any(p.is_symlink() for p in figures.rglob("*")):
        raise _outside("Bundle figures must not contain links")
    try:
        bundle = load(directory, inside=root)
        if checks_project_files():
            from .._django._evidence_request import article_content

            article = article_content(bundle)
            return article.bundle, article
        return bundle, None
    except BundleMissingError:
        return None
    except BundleError as exc:
        raise ApiProblem(422, "live-paper.invalid_bundle", str(exc)) from None


def _required_state(call):
    state = _bundle_state(call)
    if state is None:
        raise ApiProblem(
            404,
            "live-paper.paper_not_found",
            GUEST_PAPER_UNAVAILABLE if call.project.is_guest
            else "The project has no Live Paper bundle yet; compile its manuscript first",
        )
    return state


def _required(call) -> Bundle:
    return _required_state(call)[0]


def _placement(claim) -> tuple[str | None, int | None]:
    """``(document, page)`` where *claim* is first printed: the manuscript,
    else the supplement, else ``(None, None)``."""
    for document, key in (
        ("manuscript", "anchor"),
        ("supplementary", SUPPLEMENTARY_ANCHOR),
    ):
        anchor = claim.extras.get(key)
        page = anchor.get("page") if isinstance(anchor, dict) else None
        if isinstance(page, int):
            return document, page
    return None, None


def _page(claim) -> int | None:
    return _placement(claim)[1]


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
        "document": _placement(claim)[0],
        "verified_at": claim.verified_at,
        # null: not known (see scitex_live_paper._coverage._in_text)
        "in_text": claim.in_text,
    }


def _formats(bundle: Bundle, article=None) -> list:
    root = Path(bundle.root)
    found = [
        fmt
        for fmt, (name, _kind) in FILE_FORMATS.items()
        if (root / name).is_file()
        and may_read_file(root / name)
        and (fmt != "claims" or article is None)
    ]
    return [*found, "bundle"]


def _legend(bundle: Bundle) -> dict:
    """The marks' legend the viewer's Key shows (the bundle's own wording)."""
    from .._django.handlers._claim_legend import read_claim_legend

    return read_claim_legend(bundle)


def _paper_row(bundle: Bundle, root: Path, article=None) -> dict:
    state = bundle.paper_state
    proof = bundle.self_proof
    # Only what stands in this version of the paper is counted for it.
    claims = claims_in_text(bundle.claims)
    return {
        "id": str(bundle.root.relative_to(root)) or ".",
        "manuscript": bundle.manuscript_path.name,
        "claim_count": len(claims),
        "claims_by_status": dict(sorted(Counter(c.status for c in claims).items())),
        "claims_not_in_text": len(bundle.claims) - len(claims),
        "claims_place_unknown": sum(c.in_text is None for c in claims),
        "schema": bundle.schema_version,
        "stage": state.stage,
        "version": state.version,
        "doi": state.doi,
        "built_at": state.built_at,
        "dag_present": bool(bundle.dag.strip()),
        "self_proof": proof.to_dict() if proof is not None else None,
        "legend": _legend(bundle),
        "formats": _formats(bundle, article),
    }


@_project_files
def list_papers(call):
    state = _bundle_state(call)
    root = Path(call.project.root).resolve()
    rows = [] if state is None else [_paper_row(state[0], root, state[1])]
    page = rows[call.offset : call.offset + call.limit]
    return ApiPage(page, has_more=call.offset + len(page) < len(rows), total=len(rows))


@_project_files
def list_claims(call):
    bundle = _required(call)
    status = (call.params.get("status") or "").strip()
    kind = (call.params.get("type") or "").strip()
    query = (call.params.get("q") or "").strip().lower()
    claims = [
        c
        for c in bundle.claims
        if (not status or c.status == status)
        and (not kind or c.claim_type == kind)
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


def _evidence(bundle: Bundle, claim_id: str, article=None) -> dict | None:
    """The claim's entry of the bundle's review packet, or ``None``.

    The same packet the viewer's evidence pane reads: state, reason, the
    source value the provider read, and the trace graph (nodes, scripts,
    failing nodes). ``None`` when the bundle has no valid evidence report.
    """
    from ..evidence import ContractError, build_review_packet, find_claim

    try:
        if article is None:
            path = Path(bundle.root) / EVIDENCE_REPORT
            if (
                path.is_symlink()
                or not path.is_file()
                or path.stat().st_size > MAX_REPORT_BYTES
            ):
                return None
            report = json.loads(path.read_text(encoding="utf-8"))
        else:
            from copy import deepcopy

            report = deepcopy(article.visible_report(article.report))
            if report is None:
                return None
        report["project_root"] = "."
        packet = build_review_packet(report)
    except (ContractError, KeyError, TypeError, ValueError, OSError):
        return None
    entry = find_claim(packet, claim_id)
    if entry is None:
        return None
    entry = dict(entry)
    entry.pop("graph_url", None)
    return entry


@_project_files
def get_claim(call):
    bundle, article = _required_state(call)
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
        "supplementary_anchor": (
            dict(claim.extras[SUPPLEMENTARY_ANCHOR])
            if isinstance(claim.extras.get(SUPPLEMENTARY_ANCHOR), dict)
            else None
        ),
        "metadata": dict(metadata) if isinstance(metadata, dict) else None,
        "evidence": _evidence(bundle, claim.claim_id, article),
    }


# --------------------------------------------------------------------- download


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open_article_file(path) as stream:
        while chunk := stream.read(1_048_576):
            digest.update(chunk)
    return digest.hexdigest()


def _archive_members(directory: Path) -> list:
    """Regular files of the bundle an archive holds, bundle-relative."""
    names = [n for n in (*BUNDLE_MEMBERS, *ARCHIVE_EXTRAS) if n != "figz"]
    members = [n for n in names if (directory / n).is_file()]
    figures = directory / "figz"
    if figures.is_dir():
        members += sorted(
            p.relative_to(directory).as_posix()
            for p in figures.rglob("*")
            if p.is_file() and not p.is_symlink()
        )
    return members


def _archive_name(project) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", str(project.name)).strip(".-")
    return f"{stem or 'paper'}-live-paper.zip"


@_project_files
def download_paper(call):
    from scitex_sdk.host import download_link

    bundle, article = _required_state(call)
    fmt = call.params.get("format") or "pdf"
    root = Path(call.project.root).resolve()
    directory = Path(bundle.root).resolve()
    prefix = directory.relative_to(root)
    if fmt == "bundle":
        members = [
            (prefix / name).as_posix()
            for name in _archive_members(directory)
            if may_read_file(directory / name)
            and (
                article is None
                or (
                    name.startswith("figz/")
                    or name in {"manuscript.pdf", "manuscript.tex", "supplementary.pdf"}
                )
                and article.archive_member(name)
            )
        ]
        filename = _archive_name(call.project)
        link = download_link(call.request, call.project, members, filename=filename)
        return {
            "format": fmt,
            "filename": filename,
            "content_type": "application/zip",
            "size_bytes": None,
            "sha256": None,
            "path": None,
            "files": members,
            "download_url": link.url,
            "expires_at": link.expires_at,
        }
    name, content_type = FILE_FORMATS[fmt]
    target = directory / name
    if (
        not target.is_file()
        or not may_read_file(target)
        or (fmt == "claims" and article is not None)
    ):
        raise ApiProblem(
            404,
            "live-paper.format_unavailable",
            f"The paper has no {name}",
        )
    relative = (prefix / name).as_posix()
    link = download_link(call.request, call.project, relative)
    return {
        "format": fmt,
        "filename": name,
        "content_type": content_type,
        "size_bytes": target.stat().st_size,
        "sha256": _sha256(target),
        "path": relative,
        "files": [relative],
        "download_url": link.url,
        "expires_at": link.expires_at,
    }


# -------------------------------------------------------------------- citations


def _citation_rows(bundle) -> list:
    """What the Citations tab lists: the bundle's citation claims, each with
    the PDF-bound verification of the same key (``pdf_verification``) when
    the bundle has one. A bundle from an older registry (no citation claims)
    lists its PDF-bound verifications instead."""
    from .._django.handlers._citation_claims import read_citation_claims
    from .._django.handlers._citation_verification import (
        read_citation_verification,
    )

    verified = read_citation_verification(bundle)
    claims = read_citation_claims(bundle)["items"]
    if claims:
        return [
            {"key": c["cite_key"], **c, "pdf_verification": verified.get(c["cite_key"])}
            for c in claims
        ]
    return [{"key": key, **entry} for key, entry in sorted(verified.items())]


@_project_files
def list_citations(call):
    bundle = _required(call)
    status = (call.params.get("status") or "").strip()
    rows = [
        row
        for row in _citation_rows(bundle)
        if not status or row.get("status") == status
    ]
    page = rows[call.offset : call.offset + call.limit]
    return ApiPage(page, has_more=call.offset + len(page) < len(rows), total=len(rows))


# --------------------------------------------------------------------- comments


def _comments(bundle, article):
    return read_comments(bundle.root) if article is None or article.complete else []


@_project_files
def list_comments(call):
    bundle, article = _required_state(call)
    claim_id = (call.params.get("claim_id") or "").strip()
    page_no = call.params.get("page")
    rows = [
        c
        for c in _comments(bundle, article)
        if (not claim_id or (c.get("target") or {}).get("claim_id") == claim_id)
        and (page_no is None or (c.get("target") or {}).get("page") == page_no)
    ]
    page = rows[call.offset : call.offset + call.limit]
    return ApiPage(page, has_more=call.offset + len(page) < len(rows), total=len(rows))


@_project_files
def get_comment(call):
    bundle, article = _required_state(call)
    comment = next(
        (c for c in _comments(bundle, article) if c.get("id") == call.id), None
    )
    if comment is None:
        raise ApiProblem(
            404, "live-paper.comment_not_found", "No such comment on this paper"
        )
    return comment


def _author(call) -> str | None:
    user = getattr(call.caller, "user", None)
    name = getattr(user, "get_username", None)
    return name() if callable(name) else None


@_project_files
def create_comment(call):
    from scitex_sdk.host import AccessError, require_storage_write

    bundle = _required(call)
    candidate = {"body": call.params.get("body"), "target": call.params.get("target")}
    if call.params.get("kind"):
        candidate["kind"] = call.params["kind"]
    author = _author(call)
    if author:
        candidate["author"] = author
    stored, error = validate_comment(candidate)
    if error is not None:
        raise ApiProblem(400, "live-paper.invalid_comment", error)
    comment = new_comment(stored)
    require_storage_write(
        call.request, call.project, incoming_sizes=[encoded_size(comment)]
    )
    root = Path(call.project.root).resolve()
    try:
        with open_project_folder(root, Path(bundle.root)) as folder:
            append_comment(folder, comment)
    except (PermissionError, AccessError):
        raise _outside(f"{COMMENTS_FILENAME} is a link") from None
    return comment


# EOF
