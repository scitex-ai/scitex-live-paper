"""Figures a bundle ships (``figz/<id>.svg|png|jpg|jpeg``), as inline reader thumbnails.

The manuscript's ``\\includegraphics{path}`` selects a figure by its file stem
only; the TeX path is never opened. Each figure is embedded as a ``data:``
image, so the page needs no extra endpoint and an SVG's scripts never run
(an ``<img>`` does not execute them).
"""

from __future__ import annotations

import base64
from collections.abc import Callable, Iterable
from pathlib import PurePosixPath

__all__ = ["FIGURE_MEDIA_TYPES", "MAX_FIGURE_BYTES", "figure_entries"]

#: Shipped figure formats, in order of preference for one stem. A bundle
#: ships the file a figure claim verifies, so a figure saved as JPEG is
#: carried as JPEG (its bytes are what the claim's hash covers). Every
#: format here is shown through an ``<img>``.
FIGURE_MEDIA_TYPES = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
#: Larger figures keep the plain figure note instead of bloating the page.
MAX_FIGURE_BYTES = 4_194_304  # 4 MiB


def figure_entries(
    names: Iterable[str], read: Callable[[str], bytes | None]
) -> dict[str, dict[str, str]]:
    """``{stem: {"id": stem, "src": data URI}}`` for the shipped figure *names*.

    *names* are file names inside ``figz/``; *read* returns a name's bytes
    (``None`` when it cannot be read within :data:`MAX_FIGURE_BYTES`). For one
    stem, SVG is preferred, then PNG, then JPEG; other files are ignored.
    """
    rank = list(FIGURE_MEDIA_TYPES)
    chosen: dict[str, str] = {}
    for name in names:
        path = PurePosixPath(name)
        suffix = path.suffix.lower()
        if len(path.parts) != 1 or suffix not in FIGURE_MEDIA_TYPES or not path.stem:
            continue
        current = chosen.get(path.stem)
        if current is None or rank.index(suffix) < rank.index(
            PurePosixPath(current).suffix.lower()
        ):
            chosen[path.stem] = name
    figures = {}
    for stem, name in sorted(chosen.items()):
        content = read(name)
        if content is None:
            continue
        media = FIGURE_MEDIA_TYPES[PurePosixPath(name).suffix.lower()]
        encoded = base64.b64encode(content).decode("ascii")
        figures[stem] = {"id": stem, "src": f"data:{media};base64,{encoded}"}
    return figures
