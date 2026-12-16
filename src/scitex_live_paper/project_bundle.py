#!/usr/bin/env python3
"""Where a project keeps its paper bundle — the one rule every reader uses.

A host's viewer, this package's Web API and its CLI all locate a project's
bundle with :func:`project_bundle_dir`, so the precedence below is stated
once. Containment (the bundle and each member stay inside the project and
are not links) is the reader's to check against its own authorization.
"""

from __future__ import annotations

from pathlib import Path

#: Locations relative to the project root, in precedence order: the bundle
#: Writer publishes (SERI and other Writer flows), a bundle the author placed,
#: the one a host builds from the compiled manuscript, then the project root.
PROJECT_BUNDLE_LOCATIONS = (
    ".scitex/writer/live-paper/bundle",
    "data/live_paper/bundle",
    ".scitex/live_paper/bundle",
    ".",
)
DAG_NAVIGATION_FILENAME = "dag-navigation.json"

#: The bundle members a reader opens.
BUNDLE_MEMBERS = (
    "manuscript.pdf",
    "manuscript.tex",
    "claims.json",
    "dag.mmd",
    DAG_NAVIGATION_FILENAME,
    "provenance.yaml",
    "state.yaml",
    "figz",
)


def project_bundle_dir(root: str | Path) -> Path | None:
    """The first location under *root* holding ``claims.json``, else ``None``."""
    base = Path(root)
    for location in PROJECT_BUNDLE_LOCATIONS:
        candidate = base / location
        if (candidate / "claims.json").is_file():
            return candidate
    return None


__all__ = ["BUNDLE_MEMBERS", "PROJECT_BUNDLE_LOCATIONS", "project_bundle_dir"]

# EOF
