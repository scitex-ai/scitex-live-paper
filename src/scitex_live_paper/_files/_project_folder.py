"""The bundle's folder, opened inside its project."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from scitex_sdk.files_below import Root, open_folder_below


@contextmanager
def open_project_folder(project: Path, folder: Path) -> Iterator[Root]:
    """*folder* of *project* (or *project* itself), for the ``files_below`` functions.

    ``ValueError`` when *folder* is not inside *project*;
    :class:`~scitex_sdk.host.AccessError` when it is reached through a link.
    """
    relative = Path(folder).relative_to(project)
    if not relative.parts:
        yield project
        return
    with open_folder_below(project, relative.as_posix()) as opened:
        yield opened


__all__ = ["open_project_folder"]

# EOF
