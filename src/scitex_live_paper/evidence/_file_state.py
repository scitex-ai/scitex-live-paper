"""Is each recorded file still the one that was recorded? Read again, now.

Three outcomes per file (:class:`FileChecker`): ``unchanged``, ``changed`` or
``not_checked`` with a reason (:data:`REASONS`); ``checking`` while the hash is
still being computed. "Unchanged" is said only of a file that was read.

Safety: the paths come from a report, which is input from outside. Each is
opened beneath an authorized root through the descriptor-rooted
:class:`~._django._evidence_files.ResourceReader`. A symbolic link is resolved
first and must end inside the same root; ``..``, places outside, devices,
pipes and folders are refused. No reason or path given out names the root.

Cost: files are hashed in pieces by one background thread per worker, at most
``max_file`` bytes each and ``max_total`` for one paper; a caller waits
``wait`` seconds and is then told ``checking``. A hash is remembered under the
file's root, path, device, inode, size, modification time and change time,
never under its path alone; a check with ``since`` accepts only hashes taken
after that moment (the reader's full re-check).
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
from contextvars import Context, copy_context
import time
from collections import OrderedDict, deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from .._django._evidence_files import ResourceError, ResourceReader
from ._not_published import read_not_published, read_outside_reason, reason_for

__all__ = [
    "CHANGED",
    "CHECKING",
    "MAX_FILE_BYTES",
    "MAX_TOTAL_BYTES",
    "NOT_CHECKED",
    "REASONS",
    "UNCHANGED",
    "FileChecker",
    "FileRef",
    "same_hash",
    "usable_hash",
]

UNCHANGED = "unchanged"
CHANGED = "changed"
NOT_CHECKED = "not_checked"
CHECKING = "checking"

#: Why a file was not checked. ``not_included``: it does not travel with this
#: copy of the paper and there is no project here to look in. ``external``: the
#: record itself says that it lay outside the project (``outside``: its path
#: leads out, which the record did not say). ``not_published``: the author keeps it
#: out of the published project and says why (:mod:`._not_published`).
REASONS = ("missing", "not_included", "not_published", "external", "too_large", "unreadable", "outside", "no_hash")

MAX_FILE_BYTES = 256 * 1024 * 1024
MAX_TOTAL_BYTES = 1024 * 1024 * 1024
_CHUNK = 1 << 20
_MAX_REMEMBERED = 8192

#: A SHA-256, or a shortened form of at least 16 characters (often 32).
_HASH = re.compile(r"^[0-9a-f]{16,64}$")


def usable_hash(recorded: Any) -> str | None:
    """The recorded SHA-256 (or its shortened form) in lower case, else None."""
    if not isinstance(recorded, str):
        return None
    text = recorded.strip().lower().removeprefix("sha256:")
    return text if _HASH.match(text) else None


def same_hash(recorded: str, current: str) -> bool:
    """True when *recorded* is the full digest or a shortened prefix of it."""
    text = usable_hash(recorded)
    return text is not None and current.startswith(text)


@dataclass(frozen=True)
class FileRef:
    """One recorded file: its path in the project and the hash of the record."""

    path: str | None
    recorded: str | None
    #: "script", "input", "output" or "cited" (the file the number was read from).
    role: str = "input"
    external: bool = False

    @property
    def key(self) -> str:
        """The same for the same file with the same recorded content; it shows no path."""
        name = f"{self.path or ''}#{(usable_hash(self.recorded) or '')[:16]}"
        return hashlib.sha256(name.encode("utf-8", "surrogatepass")).hexdigest()[:20]


@dataclass
class _Job:
    """One file to hash: done when ``event`` is set."""

    root: Path
    name: str
    identity: tuple
    context: Context
    event: threading.Event = field(default_factory=threading.Event)
    started: float | None = None


_WORK = threading.Condition()
#: identity -> (digest or None when it could not be read, when it was taken)
_REMEMBERED: OrderedDict[tuple, tuple[str | None, float]] = OrderedDict()
_WAITING: dict[tuple, _Job] = {}
_QUEUE: deque[_Job] = deque()
_worker: threading.Thread | None = None
_worker_pid: int | None = None


def _identity(root: Path, name: str, info: os.stat_result) -> tuple:
    return (
        str(root),
        name,
        info.st_dev,
        info.st_ino,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def _digest(job: _Job) -> tuple[tuple, str | None]:
    """``(identity, sha256)`` of the job's file as it is read; None when it cannot be."""
    try:
        with (
            ResourceReader(job.root) as reader,
            reader.open_regular_file(job.name) as stream,
        ):
            info = os.fstat(stream.fileno())
            before, left = _identity(job.root, job.name, info), info.st_size
            found = hashlib.sha256()
            while left > 0 and (chunk := stream.read(min(_CHUNK, left))):
                found.update(chunk)
                left -= len(chunk)
            after = _identity(job.root, job.name, os.fstat(stream.fileno()))
    except (ResourceError, OSError):
        return job.identity, None
    # Written to while it was read: the hash belongs to no state of the file.
    return (
        (before, found.hexdigest())
        if before == after
        else (("changing", *before), None)
    )


def _run() -> None:
    while True:
        with _WORK:
            while not _QUEUE:
                _WORK.wait()
            job = _QUEUE.popleft()
            job.started = time.time()
        try:
            identity, digest = job.context.run(_digest, job)
        except Exception:  # the thread must outlive any one file
            identity, digest = job.identity, None
        with _WORK:
            _REMEMBERED[identity] = (digest, job.started)
            _REMEMBERED.move_to_end(identity)
            while len(_REMEMBERED) > _MAX_REMEMBERED:
                _REMEMBERED.popitem(last=False)
            if _WAITING.get(job.identity) is job:
                del _WAITING[job.identity]
        job.event.set()


def _submit(root: Path, name: str, identity: tuple, since: float) -> _Job:
    """The waiting job for this file, or a new one (called with the lock held)."""
    global _worker, _worker_pid
    if _worker_pid != os.getpid():  # a forked worker has no copy of the thread
        _worker, _worker_pid = None, os.getpid()
        _WAITING.clear()
        _QUEUE.clear()
    job = _WAITING.get(identity)
    if job is None or (job.started is not None and job.started < since):
        job = _Job(root, name, identity, copy_context())
        _WAITING[identity] = job
        _QUEUE.append(job)
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(target=_run, name="live-paper-hash", daemon=True)
        _worker.start()
    _WORK.notify()
    return job


@dataclass
class _Place:
    """Where a recorded file was found, or why it was not."""

    reason: str | None = None
    root: Path | None = None
    name: str = ""
    identity: tuple = ()
    size: int = 0
    #: The author's own words, where the reason is ``not_published``.
    why: str | None = None


def _beneath(root: str, path: str) -> bool:
    return os.path.commonpath([root, path]) == root


def _inside(root: Path, name: str) -> str | None:
    """*name* as a path beneath *root* once every link is resolved; None when it leads out."""
    if ".." in PurePosixPath(name).parts or "\x00" in name:
        return None
    try:
        real_root = os.path.realpath(root)
        real = os.path.realpath(os.path.join(real_root, name))
    except (OSError, ValueError):
        return None
    if real == real_root or not _beneath(real_root, real):
        return None
    return os.path.relpath(real, real_root)


class FileChecker:
    """The present state of recorded files beneath the paper's bundle and its project."""

    def __init__(
        self,
        bundle: Path,
        project: Path | None = None,
        *,
        copies: Mapping[str, str] | None = None,
        shipped: Iterable[str] = (),
        is_project: bool = False,
        since: float | None = None,
        wait: float = 0.4,
        max_file: int = MAX_FILE_BYTES,
        max_total: int = MAX_TOTAL_BYTES,
    ):
        self.roots = [Path(bundle)] + ([Path(project)] if project is not None else [])
        #: project path -> the copy of it the bundle carries. That copy is what
        #: the paper was made from, so it is read before the project's own file.
        self.copies = dict(copies or {})
        self.shipped = set(shipped)
        #: The bundle is said to be the project itself: true when it holds any of the files.
        self.is_project = is_project
        self.not_published = read_not_published(self.roots)
        self.outside_reason = read_outside_reason(self.roots)
        self.since = min(since, time.time()) if since else 0.0
        self.wait = wait
        self.max_file = max_file
        self.max_total = max_total
        self._places: dict[str, _Place] = {}
        self._answers: dict[FileRef, dict[str, Any]] = {}
        self._deadline: float | None = None

    # -- finding -------------------------------------------------------------
    @staticmethod
    def _look(reader: ResourceReader, name: str) -> _Place | None:
        """The regular file *name* beneath the reader's root; None when it is not there."""
        inside = _inside(reader.root, name)
        if inside is None:
            return _Place("outside")
        try:
            with reader.open_regular_file(inside) as stream:
                info = os.fstat(stream.fileno())
        except ResourceError as error:
            return None if error.status == 404 else _Place("unreadable")
        return _Place(
            None,
            reader.root,
            inside,
            _identity(reader.root, inside, info),
            info.st_size,
        )

    def _candidates(self, path: str) -> list[tuple[Path, str]]:
        """Where to look for *path*, in order; an absolute path only beneath a root it names."""
        if os.path.isabs(path):
            if ".." in PurePosixPath(path).parts:
                return []
            return [
                (root, os.path.relpath(path, root))
                for root in self.roots
                if _beneath(str(root), os.path.normpath(path))
            ]
        found = [(self.roots[0], path)]
        if path in self.copies:
            found.append((self.roots[0], self.copies[path]))
        return found + [(root, path) for root in self.roots[1:]]

    def _locate(self, readers: Mapping[Path, ResourceReader], path: str) -> _Place:
        candidates = self._candidates(path)
        if not candidates:
            return _Place("outside")
        for root, name in candidates:
            place = self._look(readers[root], name)
            if place is not None:
                return place
        return _Place("missing")

    def _find(self, paths: Iterable[str]) -> None:
        wanted = [path for path in dict.fromkeys(paths) if path not in self._places]
        if not wanted:
            return
        readers: dict[Path, ResourceReader] = {}
        try:
            for root in self.roots:
                readers[root] = ResourceReader(root).__enter__()
            for path in wanted:
                self._places[path] = self._locate(readers, path)
            here = len(self.roots) > 1 or (
                self.is_project and any(place.reason is None for place in self._places.values())
            )
            for path in wanted:
                if self._places[path].reason == "missing" and not (
                    here or path in self.shipped or self.copies.get(path) in self.shipped
                ):
                    # Neither shipped with the paper nor a project to look in.
                    self._places[path] = _Place("not_included")
                if self._places[path].reason in ("missing", "not_included"):
                    why = reason_for(self.shown(path) or "", self.not_published)
                    if why is not None:
                        self._places[path] = _Place("not_published", why=why)
        finally:
            for reader in readers.values():
                reader.__exit__(None, None, None)

    # -- hashing -------------------------------------------------------------
    def _within_limits(self) -> set[str]:
        """The paths whose files are read, smallest first until ``max_total`` is reached.

        Decided from the sizes alone, so the answer does not depend on what
        happens to be remembered.
        """
        chosen, seen, total = set(), set(), 0
        found = [
            (place.size, path)
            for path, place in self._places.items()
            if place.reason is None
        ]
        for size, path in sorted(found):
            identity = self._places[path].identity
            if identity not in seen:
                if size > self.max_file or total + size > self.max_total:
                    continue
                seen.add(identity)
                total += size
            chosen.add(path)
        return chosen

    def states(self, refs: Iterable[FileRef]) -> dict[str, dict[str, Any]]:
        """``{ref.key: {"path", "role", "state", "reason"?, "why"?, "current_hash"?}}``.

        Ask for all files at once: the limits count what was asked for, and
        one waiting time holds for the whole check.
        """
        refs = list(dict.fromkeys(refs))
        asked = [ref for ref in refs if ref not in self._answers]
        if asked:
            self._find(
                ref.path
                for ref in asked
                if isinstance(ref.path, str)
                and ref.path.strip()
                and not ref.external
                and usable_hash(ref.recorded)
            )
            allowed = self._within_limits()
            jobs = self._hash({ref.path for ref in asked} & allowed)
            for ref in asked:
                self._answers[ref] = self._state(ref, allowed, jobs)
        return {ref.key: self._answers[ref] for ref in refs}

    def _hash(self, paths: Iterable[str]) -> dict[str, _Job]:
        """Have the files not remembered read, and wait for them until this check's time is up."""
        jobs: dict[str, _Job] = {}
        with _WORK:
            for path in sorted(paths, key=lambda name: self._places[name].size):
                place = self._places[path]
                known = _REMEMBERED.get(place.identity)
                if known is None or known[1] < self.since:
                    jobs[path] = _submit(place.root, place.name, place.identity, self.since)
        if self._deadline is None:
            self._deadline = time.monotonic() + self.wait
        for job in jobs.values():
            job.event.wait(max(0.0, self._deadline - time.monotonic()))
        return jobs

    def _state(
        self, ref: FileRef, allowed: set[str], jobs: Mapping[str, _Job]
    ) -> dict[str, Any]:
        out: dict[str, Any] = {"path": self.shown(ref.path), "role": ref.role}
        if ref.external:
            if self.outside_reason:
                return {**out, "state": NOT_CHECKED, "reason": "not_published", "why": self.outside_reason}
            return {**out, "state": NOT_CHECKED, "reason": "external"}
        if (
            not usable_hash(ref.recorded)
            or not isinstance(ref.path, str)
            or not ref.path.strip()
        ):
            return {**out, "state": NOT_CHECKED, "reason": "no_hash"}
        place = self._places[ref.path]
        if place.reason is not None:
            said = {"why": place.why} if place.why else {}
            return {**out, "state": NOT_CHECKED, "reason": place.reason, **said}
        if ref.path not in allowed:
            return {**out, "state": NOT_CHECKED, "reason": "too_large"}
        job = jobs.get(ref.path)
        if job is not None and not job.event.is_set():
            return {**out, "state": CHECKING}
        with _WORK:
            known = _REMEMBERED.get(place.identity)
        if (
            known is None
        ):  # rewritten between finding and reading it: looked at next time
            return {**out, "state": CHECKING}
        if known[0] is None:
            return {**out, "state": NOT_CHECKED, "reason": "unreadable"}
        state = UNCHANGED if same_hash(ref.recorded, known[0]) else CHANGED
        return {**out, "state": state, "current_hash": known[0]}

    def shown(self, path: Any) -> str | None:
        """*path* as a reader may see it: relative, or a bare name when it lies elsewhere."""
        if not isinstance(path, str) or not path.strip():
            return None
        if not os.path.isabs(path):
            return path
        inside = self._candidates(path)
        return inside[0][1] if inside else PurePosixPath(path).name
