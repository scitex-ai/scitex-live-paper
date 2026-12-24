"""Default figure-port adapter over bundle ``figz/`` blobs.

The bundled DEFAULT for the ``figure`` port. Serves
``<bundle>/figz/<figure_id>.svg`` (preferred), ``.png``, ``.jpg`` or
``.jpeg`` as an ``<img>``
with a ``data:`` URI, so the fragment stays JSON-plain and an SVG's scripts
or event handlers never run in the reader. Provenance comes from the claim
whose ``figure_id`` matches (``source_file`` as a project path the core
links to the host's file page, ``source_hash``/``source_session`` as
text), followed by the figure file itself. A figure no claim names is still
served, with the figure file as its provenance. A ``figure_id`` that is not
a plain file name, or a missing blob, raises :class:`PortNotFound` (the
dispatcher maps it to 404).
"""

from __future__ import annotations

import base64
from collections.abc import Mapping
from html import escape
from pathlib import Path
from typing import Any

from scitex_sdk.host import AccessError

from .._files._members import open_figure
from .._renderer._figures import FIGURE_MEDIA_TYPES
from ..bundle import Bundle
from . import _fragments as fragments
from ._registry import PortNotFound
from .protocols import FIGURE_PORT


def _claim_for_figure(bundle: Bundle, figure_id: str):
    """Return the first claim whose ``figure_id`` extra matches."""
    for claim in bundle.claims:
        if claim.extras.get("figure_id") == figure_id:
            return claim
    return None


def _figure_blob(bundle: Bundle, figure_id: str) -> tuple[Path, bytes]:
    """The figure's regular, non-link file directly inside ``figz/``, and its bytes."""
    if (
        not figure_id
        or figure_id in {".", ".."}
        or any(sep in figure_id for sep in ("/", "\\", "\x00"))
    ):
        raise PortNotFound(f"invalid figure_id {figure_id!r}")
    figz = Path(bundle.figz_dir)
    for suffix in FIGURE_MEDIA_TYPES:
        blob = figz / f"{figure_id}{suffix}"
        try:
            with open_figure(bundle, blob.name) as stream:
                return blob, stream.read()
        except (OSError, AccessError):
            continue
    raise PortNotFound(f"no blob for figure_id {figure_id!r} in figz/")


#: Endings of files that are programs, not what a program made.
_PROGRAMS = {
    ".c", ".cpp", ".f90", ".go", ".ipynb", ".java", ".jl", ".js", ".m", ".pl",
    ".py", ".r", ".rmd", ".rs", ".sas", ".sh", ".sps", ".ts",
}


def _provenance(bundle: Bundle, claim, blob: Path) -> list[Mapping[str, str]]:
    """What made the figure (``code:``), the file the claim cites (``source:``), its hash.

    The program is the one its session records; a claim may also cite the program itself.
    """
    provenance = []
    script = bundle.producing_script(claim) if claim is not None else None
    if script:
        provenance.append({"label": f"code: {script}", "path": script})
    if claim is not None and claim.source_file and claim.source_file != script:
        program = Path(claim.source_file).suffix.lower() in _PROGRAMS
        kind = "code" if program else "source"
        provenance.append(
            {"label": f"{kind}: {claim.source_file}", "path": claim.source_file}
        )
    if claim is not None and claim.source_hash:
        session = f" (session {claim.source_session})" if claim.source_session else ""
        provenance.append({"label": f"hash: {claim.source_hash}{session}"})
    provenance.append({"label": f"figure file: figz/{blob.name}"})
    return provenance


class FigzFigureAdapter:
    """Serve figure fragments from the bundle's ``figz/`` directory."""

    def render_figure(
        self,
        bundle: Bundle,
        figure_id: str,
        options: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        blob, content = _figure_blob(bundle, figure_id)
        media = FIGURE_MEDIA_TYPES[blob.suffix]
        data = base64.b64encode(content).decode("ascii")
        html = (
            f'<img class="lp-figure-image" src="data:{media};base64,{data}"'
            f' alt="Figure {escape(figure_id)}"/>'
        )
        claim = _claim_for_figure(bundle, figure_id)
        fragment = fragments.figure_fragment(
            figure_id, html, _provenance(bundle, claim, blob), mime=media
        )
        # Authors can name the mutable project recipe alongside the frozen figure.
        recipe_path = claim.extras.get("recipe_path") if claim is not None else None
        if isinstance(recipe_path, str) and recipe_path:
            return {**fragment, "recipe_path": recipe_path}
        return fragment


class FigzDefaultEntry:
    """Entry-point payload for the ``scitex.livepaper.renderers`` group.

    The loaded object :func:`discover` expects: ``port`` names the §2
    port, ``name`` keys the adapter, ``adapter`` is the implementation.
    Registered in ``pyproject.toml`` as ``figz-default``.
    """

    port = FIGURE_PORT
    name = "default"
    adapter = FigzFigureAdapter()
