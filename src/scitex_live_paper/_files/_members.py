"""How :func:`scitex_live_paper.bundle.load` reads the files of a bundle.

A bundle on the reader's own machine is read as it lies there
(:class:`MemberFiles`). A host that serves its users' projects names the
project, and every member is then read inside that project
(:class:`ProjectMemberFiles`, over :mod:`scitex_sdk.files_below`).
"""

from __future__ import annotations

from pathlib import Path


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

    A member that is not a regular file of the project raises
    :class:`~scitex_live_paper.bundle.BundleError`.
    """

    def __init__(self, project: str | Path):
        self.project = Path(project).resolve()

    def root(self, path: str | Path) -> Path:
        path = Path(path)
        root = path if path.is_absolute() else self.project / path
        self._name(root)
        return root

    def _name(self, path: Path) -> str:
        from ..bundle import BundleError

        if ".." in path.parts or not path.is_relative_to(self.project):
            raise BundleError("the bundle is outside the project")
        return path.relative_to(self.project).as_posix()

    def has(self, path: Path) -> bool:
        return self._open(path, lambda stream: True) is True

    def read(self, path: Path) -> bytes | None:
        return self._open(path, lambda stream: stream.read())

    def _open(self, path: Path, use):
        from scitex_sdk.files_below import open_file_below
        from scitex_sdk.host import AccessError

        from ..bundle import BundleError

        try:
            with open_file_below(self.project, self._name(path)) as stream:
                return use(stream)
        except FileNotFoundError:
            return None
        except AccessError as exc:
            raise BundleError(f"{path.name}: {exc}") from None


#: Reads a bundle as it lies on the reader's own machine.
LOCAL_FILES = MemberFiles()

__all__ = ["LOCAL_FILES", "MemberFiles", "ProjectMemberFiles"]

# EOF
