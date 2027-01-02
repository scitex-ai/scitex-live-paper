"""The one reader for a bundle's PDF anchors sidecar.

A sidecar records where each claim is printed in the PDF: ``pdf_sha256`` (the
PDF bytes the coordinates were measured on) and ``anchors[<claim_id>] =
{"page": int, "bbox": [x0, y0, x1, y1], ...}`` in PDF points from the
bottom-left corner. scitex-writer writes it as ``<manuscript>.pdf-anchors.json``
(schema ``scitex-writer.pdf-anchors/v1``); older bundles use
``pdf-anchors.json``.

Filename precedence: ``<manuscript>.pdf-anchors.json`` is tried first, then
``pdf-anchors.json``. A bundle's other PDFs (the supplement,
``supplementary.pdf``) have only their own ``<pdf>-anchors.json``: the legacy
name belongs to the manuscript. The first candidate that passes every check below is
used; a candidate that is absent, unsafe, malformed or stale is skipped, so a
stale file never hides a current one.

A candidate is refused unless it is a regular file inside the bundle (not a
symlink, opened without following links), at most :data:`MAX_SIDECAR_BYTES`,
a JSON object with an ``anchors`` mapping, and its ``pdf_sha256`` matches the
manuscript bytes, which must themselves resolve inside the bundle. Each anchor
must have an integer page >= 1 and four finite numbers with x0 < x1 and
y0 < y1; other anchors are dropped. Absent or refused sidecars mean "no
anchors": they are optional, never an error.

:func:`scitex_live_paper.bundle.load` calls :func:`read_pdf_anchors`, so every
consumer (static viewer, Django handlers, host-served bundles) gets the same
result.

Figures (optional, added within v1; JSON Schema ``pdf-anchors.schema.json``):
``figures[<figure_id>] = {"page", "bbox", "label"?, "image"?, ...}`` records
where each figure is printed, keyed by the figure's id (figrecipe's recipe id
for a figrecipe figure). A writer also puts the same box in ``anchors`` under
that id with ``"kind": "figure"``, so a figure claim whose ``claim_id`` is the
figure id is marked by any reader that knows only ``anchors``.

Left bar (optional, added within v1): an anchor or figure may carry
``bar_x``, the x (PDF points from the page's left edge) of the centre line of
the vertical bar the writer draws, or would draw, left of a figure claim:
just left of the text column. A reader draws its own bar there, so it lies on
the PDF's; without it a reader draws the bar just left of ``bbox``.

Not claims (optional, added within v1): ``noclaim = [{"page", "bbox"}, ...]``
lists the regions the author declared are not results (scitex-writer's
``\\noclaim{...}`` and ``noclaimblock``, plus the word-count line and the
author/affiliation block the writer marks itself). A coverage check never
flags anything inside them. :func:`read_pdf_sidecar` returns them; invalid
entries are dropped.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
from math import isfinite
from pathlib import Path
from typing import Any

__all__ = [
    "ANCHOR_KINDS",
    "MAX_SIDECAR_BYTES",
    "PDF_ANCHORS_FILENAME",
    "pdf_anchor_issues",
    "read_pdf_anchors",
    "read_pdf_sidecar",
    "sidecar_candidates",
]

#: Optional ``anchors[<id>].kind`` values (absent means ``"claim"``).
ANCHOR_KINDS = frozenset({"claim", "figure"})

#: Legacy bundle-level name, tried after the writer's per-PDF name.
PDF_ANCHORS_FILENAME = "pdf-anchors.json"

#: Largest sidecar read; anything bigger is refused.
MAX_SIDECAR_BYTES = 1_048_576

_MAX_COORDINATE = 1_000_000


def sidecar_candidates(manuscript_path: Path, *, legacy: bool = True) -> list[Path]:
    """Sidecar paths for *manuscript_path*, in precedence order.

    *legacy* adds the bundle-level ``pdf-anchors.json`` after the PDF's own
    name; only the manuscript has it (a supplement passes ``False``).
    """
    own = manuscript_path.with_name(manuscript_path.name + "-anchors.json")
    if not legacy:
        return [own]
    return [own, manuscript_path.with_name(PDF_ANCHORS_FILENAME)]


def _valid_anchor(anchor: Any) -> bool:
    if not isinstance(anchor, dict):
        return False
    page, box = anchor.get("page"), anchor.get("bbox")
    if type(page) is not int or page < 1 or not isinstance(box, list) or len(box) != 4:
        return False
    if not all(
        type(value) in (int, float)
        and isfinite(value)
        and abs(value) <= _MAX_COORDINATE
        for value in box
    ):
        return False
    x0, y0, x1, y1 = box
    return x0 < x1 and y0 < y1


def _valid_bar_x(anchor: dict) -> bool:
    value = anchor.get("bar_x")
    return (
        type(value) in (int, float)
        and isfinite(value)
        and abs(value) <= _MAX_COORDINATE
    )


#: Most occurrences kept per anchor (a claim printed in many places).
_MAX_OCCURRENCES = 64

#: Most not-a-claim regions kept from one sidecar.
_MAX_NOCLAIM = 4_096


def _placement(anchor: dict) -> dict[str, Any]:
    """The fields a reader uses: page, bbox and, when valid, bar_x and occurrences.

    ``occurrences`` (every place the claim is printed: the writer's
    ``occurrences``, else its ``rects``) is kept when it names a place other
    than the anchor itself, each entry a valid ``{"page", "bbox"}``. A writer
    may or may not list the first appearance there; a claim printed twice
    (in the text and in a table) may list only its second.
    """
    placed = {"page": anchor["page"], "bbox": anchor["bbox"]}
    if _valid_bar_x(anchor):
        placed["bar_x"] = anchor["bar_x"]
    for key in ("occurrences", "rects"):
        listed = anchor.get(key)
        if not isinstance(listed, list):
            continue
        valid = [
            {"page": item["page"], "bbox": item["bbox"]}
            for item in listed[:_MAX_OCCURRENCES]
            if _valid_anchor(item)
        ]
        own = {"page": anchor["page"], "bbox": anchor["bbox"]}
        if any(item != own for item in valid):
            placed["occurrences"] = valid
            break
    return placed


def _read_sidecar(path: Path) -> Any:
    """Parse *path* as JSON if it is a small regular file reached without links."""
    from ._files._project_access import (
        checks_project_files,
        may_read_file,
        open_article_file,
    )

    if checks_project_files():
        if not may_read_file(path):
            return None
        try:
            with open_article_file(path) as stream:
                data = stream.read(MAX_SIDECAR_BYTES + 1)
            return json.loads(data) if len(data) <= MAX_SIDECAR_BYTES else None
        except (OSError, ValueError, RecursionError):
            return None
    if path.is_symlink():
        return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        with os.fdopen(os.open(path, flags), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return None
            data = stream.read(MAX_SIDECAR_BYTES + 1)
        if len(data) > MAX_SIDECAR_BYTES:
            return None
        return json.loads(data)
    except (OSError, ValueError, RecursionError):
        return None


def _sha256(path: Path) -> str | None:
    from ._files._project_access import open_article_file

    digest = hashlib.sha256()
    try:
        with open_article_file(path) as stream:
            for chunk in iter(lambda: stream.read(131_072), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def _noclaim_regions(payload: dict) -> list[dict[str, Any]]:
    listed = payload.get("noclaim")
    if not isinstance(listed, list):
        return []
    return [
        {"page": item["page"], "bbox": item["bbox"]}
        for item in listed[:_MAX_NOCLAIM]
        if _valid_anchor(item)
    ]


def read_pdf_sidecar(
    root: Path, manuscript_path: Path, *, legacy: bool = True
) -> tuple[Path | None, dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Return ``(sidecar_path, anchors, noclaim)`` for the bundle's PDF *manuscript_path*.

    *legacy* also tries ``pdf-anchors.json`` (the manuscript only; see
    :func:`sidecar_candidates`). ``anchors`` is ``{claim_id: {"page", "bbox", "bar_x"?, "occurrences"?}}``;
    ``noclaim`` the valid ``{"page", "bbox"}`` regions marked as not claims.
    ``(None, {}, [])`` when no candidate sidecar is usable (see module
    docstring).
    """
    if manuscript_path.suffix.lower() != ".pdf":
        return None, {}, []
    root = Path(root)
    try:
        if not manuscript_path.resolve().is_relative_to(root.resolve()):
            return None, {}, []
    except OSError:
        return None, {}, []
    pdf_digest: str | None = None
    for sidecar in sidecar_candidates(manuscript_path, legacy=legacy):
        if sidecar.parent.resolve() != root.resolve():
            continue
        payload = _read_sidecar(sidecar)
        if not isinstance(payload, dict) or not isinstance(
            payload.get("anchors"), dict
        ):
            continue
        if pdf_digest is None:
            pdf_digest = _sha256(manuscript_path)
            if pdf_digest is None:
                return None, {}, []
        if payload.get("pdf_sha256") != pdf_digest:
            continue
        anchors = {
            key: _placement(anchor)
            for key, anchor in payload["anchors"].items()
            if isinstance(key, str) and _valid_anchor(anchor)
        }
        return sidecar, anchors, _noclaim_regions(payload)
    return None, {}, []


def read_pdf_anchors(
    root: Path, manuscript_path: Path
) -> tuple[Path | None, dict[str, dict[str, Any]]]:
    """Return ``(sidecar_path, {claim_id: {"page", "bbox", "bar_x"?}})`` for the bundle.

    ``(None, {})`` when no candidate sidecar is usable (see module docstring).
    """
    sidecar, anchors, _noclaim = read_pdf_sidecar(root, manuscript_path)
    return sidecar, anchors


def pdf_anchor_issues(
    root: Path, manuscript_path: Path, *, legacy: bool = True
) -> list[str]:
    """Contract violations of the bundle's PDF anchors sidecars, as messages.

    *legacy* also checks ``pdf-anchors.json`` (the manuscript only). Absence is not an issue (the sidecar is optional). A present candidate
    that a reader would skip (malformed, or measured on another PDF), and
    anchors or figure entries a reader would drop, are.
    """
    if manuscript_path.suffix.lower() != ".pdf":
        return []
    issues: list[str] = []
    digest = None
    for sidecar in sidecar_candidates(manuscript_path, legacy=legacy):
        if not sidecar.exists() and not sidecar.is_symlink():
            continue
        name = sidecar.name
        payload = _read_sidecar(sidecar)
        if not isinstance(payload, dict) or not isinstance(
            payload.get("anchors"), dict
        ):
            issues.append(f"{name}: not a readable JSON object with an 'anchors' map")
            continue
        digest = digest or _sha256(manuscript_path)
        if payload.get("pdf_sha256") != digest:
            issues.append(
                f"{name}: pdf_sha256 does not match {manuscript_path.name} (ignored)"
            )
        for key, anchor in payload["anchors"].items():
            if not _valid_anchor(anchor):
                issues.append(
                    f"{name}: anchor {key!r} needs page >= 1 and bbox [x0, y0, x1, y1]"
                )
            elif anchor.get("kind", "claim") not in ANCHOR_KINDS:
                issues.append(
                    f"{name}: anchor {key!r} kind {anchor.get('kind')!r} is not one of {sorted(ANCHOR_KINDS)}"
                )
            elif "bar_x" in anchor and not _valid_bar_x(anchor):
                issues.append(f"{name}: anchor {key!r} bar_x must be a finite number")
        noclaim = payload.get("noclaim", [])
        if not isinstance(noclaim, list):
            issues.append(f"{name}: 'noclaim' must be a list of {{page, bbox}} regions")
        else:
            for index, region in enumerate(noclaim):
                if not _valid_anchor(region):
                    issues.append(
                        f"{name}: noclaim[{index}] needs page >= 1 and bbox [x0, y0, x1, y1]"
                    )
        figures = payload.get("figures", {})
        if not isinstance(figures, dict):
            issues.append(f"{name}: 'figures' must be an object keyed by figure id")
            continue
        for key, figure in figures.items():
            if not _valid_anchor(figure):
                issues.append(
                    f"{name}: figure {key!r} needs page >= 1 and bbox [x0, y0, x1, y1]"
                )
            elif not _valid_anchor(payload["anchors"].get(key)):
                issues.append(
                    f"{name}: figure {key!r} has no matching entry in 'anchors'"
                )
    return issues
