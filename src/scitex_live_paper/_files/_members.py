"""How :func:`scitex_live_paper.bundle.load` reads the files of a bundle.

A bundle on the reader's own machine is read as it lies there
(:class:`MemberFiles`). A host that serves its users' projects names the
project, and every member is then read inside that project
(:class:`ProjectMemberFiles`, over :mod:`scitex_sdk.files_below`). In such a
host a bundle without a named project is refused, never read as a local one
(:func:`member_files`).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from ._project_access import checks_project_files, may_read_file, open_article_file


def serves_users() -> bool:
    """Whether this process serves a host's users: a Django host that is not the
    local server. The command line and a plain Python program do not."""
    try:
        from django.conf import settings
    except ImportError:
        return False
    if not settings.configured:
        return False
    from scitex_sdk.host import is_hosted

    return is_hosted()


class MemberFiles:
    """The files of a bundle on the reader's own machine."""

    def root(self, path: str | Path) -> Path:
        """The bundle directory *path*."""
        return Path(path).expanduser().resolve()

    def has(self, path: Path) -> bool:
        """Whether *path* is there."""
        return path.exists()

    def read(self, path: Path) -> bytes | None:
        """The bytes of *path*, ``None`` when it is not there."""
        return path.read_bytes() if path.exists() else None

    def text(self, path: Path) -> str | None:
        """The text of *path* (UTF-8, any line ends), ``None`` when it is not there."""
        data = self.read(path)
        if data is None:
            return None
        return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


class ProjectMemberFiles(MemberFiles):
    """The files of a bundle inside one project.

    The project's own folder may be reached through a link (a host's data disk
    often is); below it nothing is. Anything else raises
    :class:`~scitex_live_paper.bundle.BundleOutsideProjectError`.
    """

    def __init__(self, project: str | Path):
        self.project = Path(project).resolve()

    def root(self, path: str | Path) -> Path:
        path = Path(path)
        if not path.is_absolute():
            path = self.project / path
        if ".." not in path.parts:
            # However the path to the project is written, compare the same
            # form: what is below the project is kept as given, unresolved.
            for above in (path, *path.parents):
                if above == self.project or above.resolve() == self.project:
                    return self.project / path.relative_to(above)
        raise self._outside("The bundle")

    def _outside(self, what: str, why: str = "is not inside the project"):
        from ..bundle import BundleOutsideProjectError

        return BundleOutsideProjectError(f"{what} {why}")

    def has(self, path: Path) -> bool:
        return self._open(path, lambda stream: True) is True

    def read(self, path: Path) -> bytes | None:
        return self._open(path, lambda stream: stream.read())

    def _open(self, path: Path, use):
        from scitex_sdk.files_below import open_file_below
        from scitex_sdk.host import AccessError

        if checks_project_files():
            if not may_read_file(path):
                return None
            try:
                with open_article_file(path) as stream:
                    return use(stream)
            except FileNotFoundError:
                return None

        name = path.relative_to(self.project).as_posix()
        try:
            with open_file_below(self.project, name) as stream:
                return use(stream)
        except FileNotFoundError:
            return None
        except AccessError:
            raise self._outside(path.name, "is not a file of the project") from None


#: Reads a bundle as it lies on the reader's own machine.
LOCAL_FILES = MemberFiles()


def member_files(inside: str | Path | None) -> MemberFiles:
    """The reader for a bundle of the project *inside*, or for a local one."""
    if inside is not None:
        return ProjectMemberFiles(inside)
    if serves_users():
        from ..bundle import BundleError

        raise BundleError(
            "The host did not name the project of this paper "
            "(BundleContext.resource_root, or bundle.load(path, inside=project))"
        )
    return LOCAL_FILES


@contextmanager
def open_figure(bundle, name: str) -> Iterator[BinaryIO]:
    """The file *name* of the bundle's ``figz/``, open for reading.

    ``FileNotFoundError`` or :class:`~scitex_sdk.host.AccessError` when it is
    not a regular file there. In a host ``figz/`` itself is a real folder of
    the bundle; a local reader may keep it elsewhere.
    """
    from scitex_sdk.files_below import open_file_below

    figz = Path(bundle.figz_dir)
    if checks_project_files():
        with open_article_file(figz / name) as stream:
            yield stream
        return
    if not serves_users():
        figz = figz.resolve()
    with open_file_below(figz.parent, f"{figz.name}/{name}") as stream:
        yield stream


__all__ = [
    "LOCAL_FILES",
    "MemberFiles",
    "ProjectMemberFiles",
    "member_files",
    "open_figure",
    "serves_users",
]

# EOF
