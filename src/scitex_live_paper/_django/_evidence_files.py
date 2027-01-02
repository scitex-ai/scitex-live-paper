"""Descriptor-rooted reads for an authorized manuscript resource directory."""

from __future__ import annotations

import errno
import os
import stat
from contextlib import contextmanager
from pathlib import Path

from .._files._project_access import (
    ProjectFileStream,
    checks_project_files,
    may_read_file,
)

#: A report carries each claim's graph and, from providers that pre-draw them,
#: an SVG drawing of a few hundred kB per claim: 64 MiB holds a paper with a
#: couple of hundred drawn claims.
DEFAULT_MAX_REPORT_BYTES = 64 * 1024 * 1024
DEFAULT_MAX_TEXT_BYTES = 4 * 1024 * 1024


class ResourceError(Exception):
    """A refused paper resource read, with the HTTP status to answer.

    A size refusal (413) carries the configured *limit* and the resource's
    *size* in bytes (when known), so the reader can say how far over it is.
    """

    def __init__(
        self,
        message: str,
        status: int,
        *,
        limit: int | None = None,
        size: int | None = None,
    ):
        self.status = status
        self.limit = limit
        self.size = size
        super().__init__(message)

    def payload(self) -> dict:
        """The JSON error body: ``error``, plus ``code``/``limit_bytes``/``size_bytes`` for a 413."""
        body: dict = {"error": str(self)}
        if self.status == 413:
            body["code"] = "too_large"
            if self.limit is not None:
                body["limit_bytes"] = self.limit
            if self.size is not None:
                body["size_bytes"] = self.size
        return body


def too_large(message: str, *, limit: int, size: int | None) -> ResourceError:
    """The 413 refusal of a resource over its *limit* (*size* when it is known)."""
    return ResourceError(message, 413, limit=limit, size=size)


def _filesystem_error(error: OSError) -> ResourceError:
    if isinstance(error, FileNotFoundError) or error.errno == errno.ENOENT:
        return ResourceError("Paper resource not found", 404)
    if error.errno in {errno.ELOOP, errno.ENOTDIR, errno.EACCES, errno.EPERM}:
        return ResourceError("Paper resource is not accessible", 403)
    return ResourceError("Paper resource storage is unavailable", 503)


class ResourceReader:
    """Open regular files without following replaceable path components.

    The host supplies this root. A report's project_root never selects it.
    Each request owns its descriptors; no cwd or environment is changed.
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        self._fd = None

    def __enter__(self):
        if not self.root.is_absolute() or ".." in self.root.parts:
            raise ResourceError("An absolute paper resource root is required", 503)
        if not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
            raise ResourceError("Secure paper resource reads are unavailable", 503)
        flags = getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY | os.O_NOFOLLOW
        cursor = None
        try:
            cursor = os.open(self.root.anchor, flags)
            for component in self.root.parts[1:]:
                child = os.open(component, flags, dir_fd=cursor)
                os.close(cursor)
                cursor = child
            self._fd = cursor
        except OSError as error:
            if cursor is not None:
                os.close(cursor)
            raise _filesystem_error(error) from None
        return self

    def __exit__(self, *_args):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None

    def _relative_path(self, name: str | Path) -> Path:
        path = Path(name)
        if path.is_absolute():
            try:
                path = path.relative_to(self.root)
            except ValueError:
                raise ResourceError(
                    "Paper resources must stay inside the authorized root", 403
                ) from None
        if not path.parts or any(part == ".." for part in path.parts):
            raise ResourceError("Paper resource path is invalid", 403)
        return path

    def _open(
        self,
        name: str | Path,
        last_flags: int = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    ):
        path = self._relative_path(name)
        if self._fd is None:
            raise ResourceError("Paper resource reader is not open", 503)
        flags = getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY | os.O_NOFOLLOW
        cursor = os.dup(self._fd)
        try:
            for component in path.parts[:-1]:
                child = os.open(component, flags, dir_fd=cursor)
                os.close(cursor)
                cursor = child
            return os.open(path.parts[-1], last_flags, dir_fd=cursor)
        except OSError as error:
            raise _filesystem_error(error) from None
        except ValueError:
            raise ResourceError("Paper resource path is invalid", 400) from None
        finally:
            os.close(cursor)

    def names(self, directory: str | Path) -> list[str]:
        """Sorted names of the regular files directly in *directory* beneath the root.

        No symbolic link is followed, neither on the way to the directory nor
        as an entry: a link is not listed.
        """
        descriptor = self._open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            found = []
            for name in os.listdir(descriptor):
                try:
                    info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISREG(info.st_mode) and may_read_file(
                    self.root / directory / name
                ):
                    found.append(name)
            return sorted(found)
        except OSError as error:
            raise _filesystem_error(error) from None
        finally:
            os.close(descriptor)

    def open_stream(self, name: str | Path):
        """The regular file *name*, open for reading; the caller closes it."""
        if checks_project_files():
            from scitex_sdk.host import AccessError, CapabilityUnavailable

            if self._fd is None:
                raise ResourceError("Paper resource reader is not open", 503)
            try:
                return ProjectFileStream(self.root / self._relative_path(name))
            except CapabilityUnavailable as error:
                raise ResourceError(str(error), 503) from None
            except AccessError as error:
                raise ResourceError(
                    "Paper resource is not accessible", error.status
                ) from None
            except OSError as error:
                raise _filesystem_error(error) from None
        stream = os.fdopen(self._open(name), "rb")
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            stream.close()
            raise ResourceError("Paper resource must be a regular file", 403)
        return stream

    @contextmanager
    def open_regular_file(self, name: str | Path):
        """Open a regular file beneath the root for a bounded caller operation."""
        try:
            with self.open_stream(name) as stream:
                yield stream
        except OSError as error:
            raise _filesystem_error(error) from None

    def check_regular_file(self, name: str) -> None:
        """Check that a source can be opened beneath the root without reading it."""
        with self.open_regular_file(name):
            pass

    def read(self, name: str, *, limit: int) -> bytes:
        if type(limit) is not int or limit <= 0:
            raise ResourceError(
                "Paper resource limits are not configured correctly", 503
            )
        try:
            with self.open_stream(name) as stream:
                info = os.fstat(stream.fileno())
                if info.st_size > limit:
                    raise too_large(
                        "Paper resource exceeds its size limit",
                        limit=limit,
                        size=info.st_size,
                    )
                content = stream.read(limit + 1)
                if len(content) > limit:
                    # Grew since fstat: its full size is not known.
                    raise too_large(
                        "Paper resource exceeds its size limit", limit=limit, size=None
                    )
                return content
        except OSError as error:
            raise _filesystem_error(error) from None
