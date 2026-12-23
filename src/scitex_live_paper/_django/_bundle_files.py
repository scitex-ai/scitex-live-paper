"""The bundle's files as the request may use them: read, and written.

Reading: a file of the bundle is opened by its real place, so what is served
is the bundle's own file. Under the local server the reader's own links are
followed first, as every program on that machine does.

Writing (comments, the event log): the caller needs write access to the
project the bundle is in, room in its storage, and the file is written inside
that project. The local server has one user, who may write.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from scitex_sdk.files_below import Root
from scitex_sdk.host import (
    AccessError,
    is_hosted,
    project_access,
    require_storage_write,
)

from .._files._project_folder import open_project_folder
from ._evidence_files import ResourceReader

__all__ = ["bundle_folder_to_write", "copy_bundle_file", "open_bundle_file"]


def open_bundle_file(path: str | Path):
    """The bundle's file at *path*, open for reading; the caller closes it.

    :class:`~._evidence_files.ResourceError` when it is not there or is not a
    regular file of its folder.
    """
    path = Path(path)
    if not is_hosted():
        path = path.resolve()
    with ResourceReader(path.parent) as reader:
        return reader.open_stream(path.name)


def copy_bundle_file(source: str | Path, target: str | Path) -> None:
    """Copy the bundle's file *source* to *target*."""
    with open_bundle_file(source) as stream, open(target, "wb") as out:
        shutil.copyfileobj(stream, out)


@contextmanager
def bundle_folder_to_write(request, bundle_root: Path, size: int) -> Iterator[Root]:
    """The bundle's folder, for the ``files_below`` functions, to write *size* bytes.

    :class:`~scitex_sdk.host.AccessError` without write access to the project
    the bundle is in; :class:`~scitex_sdk.host.CapabilityUnavailable` when the
    host does not say who may write.
    """
    bundle_root = Path(bundle_root)
    if not is_hosted():
        yield bundle_root
        return
    project = project_access(request, write=True, remember=False)
    if not bundle_root.is_relative_to(project.root):
        raise AccessError("Write access required", 403)
    require_storage_write(request, project, incoming_sizes=[size])
    with open_project_folder(project.root, bundle_root) as folder:
        yield folder


# EOF
