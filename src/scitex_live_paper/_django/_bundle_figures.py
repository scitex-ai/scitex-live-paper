"""The figures the request's bundle ships, read through the rooted reader."""

from __future__ import annotations

import os
from pathlib import Path

from scitex_live_paper._renderer._figures import MAX_FIGURE_BYTES, figure_entries

from . import services
from ._evidence_files import ResourceError, ResourceReader

__all__ = ["request_figures"]


def request_figures(request) -> dict[str, dict[str, str]]:
    """``{stem: {"id", "src"}}`` for the bundle's ``figz/`` figures.

    Only regular files directly in ``figz/`` are read, each through the
    descriptor-rooted reader (no symbolic link is followed) and within
    :data:`MAX_FIGURE_BYTES`. A bundle without figures yields ``{}``.
    """
    state = services.get_request_bundle_state(request)
    bundle = state.bundle
    try:
        with os.scandir(Path(bundle.figz_dir)) as entries:
            names = [e.name for e in entries if e.is_file(follow_symlinks=False)]
    except OSError:
        return {}
    if not names:
        return {}
    with ResourceReader(Path(bundle.root)) as reader:

        def read(name: str) -> bytes | None:
            if state.article is not None and not state.article.allows_figure(Path(name).stem):
                return None
            try:
                return reader.read(f"figz/{name}", limit=MAX_FIGURE_BYTES)
            except ResourceError:
                return None

        return figure_entries(names, read)
