#!/usr/bin/env python3
"""Where a project keeps its paper bundle — the one rule every reader uses.

A host's viewer, this package's Web API and its CLI all locate a project's
bundle with :func:`project_bundle_dir`, so the precedence below is stated
once. Containment (the bundle and each member stay inside the project and
are not links) is the reader's to check against its own authorization.

Apps hand their bundles over with :func:`register_bundle` instead of writing
into Live Paper's folders (or another package's): the bundle stays where the
app built it, and Live Paper records it in its own project state
(``<project>/.scitex/live-paper/bundles.json``). Registered bundles come
first, the most recent registration first.
"""

from __future__ import annotations

import json
import warnings
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from scitex_sdk.files_below import read_below, write_below
from scitex_sdk.host import AccessError

#: Locations relative to the project root, in precedence order: a bundle the
#: author placed, the one a host builds from the compiled manuscript, then
#: the project root itself.
PROJECT_BUNDLE_LOCATIONS = ("data/live_paper/bundle", ".scitex/live_paper/bundle", ".")

#: DEPRECATED: where Writer and other apps used to publish into a shared folder.
#: Still found (before the locations above, as hosts have opened it since
#: 2026-12-16), with a DeprecationWarning: apps call :func:`register_bundle`.
LEGACY_WRITER_BUNDLE = ".scitex/writer/live-paper/bundle"

#: Live Paper's own record of the bundles apps registered, under the project.
REGISTRY_RELPATH = ".scitex/live-paper/bundles.json"
REGISTRY_SCHEMA = "scitex-live-paper.bundle-registry/v1"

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


@dataclass(frozen=True)
class RegisteredBundle:
    """One bundle an app handed to Live Paper (paths relative to the project)."""

    path: str
    app: str
    registered_at: str
    label: str | None = None
    live_url: str | None = None
    rebuild_url: str | None = None

    def directory(self, root: str | Path) -> Path:
        return Path(root) / self.path


def _inside(root: Path, bundle: Path) -> str:
    """*bundle* as a path relative to *root*; ValueError when it is outside."""
    root_resolved = root.resolve()
    resolved = (bundle if bundle.is_absolute() else root / bundle).resolve()
    try:
        return resolved.relative_to(root_resolved).as_posix()
    except ValueError:
        raise ValueError(f"bundle {bundle} is not inside the project {root}") from None


def registered_bundles(root: str | Path) -> list[RegisteredBundle]:
    """The bundles registered for the project at *root*, most recent first.

    A missing or unreadable registry is an empty list (nothing registered).
    An entry whose path is not inside the project is left out.
    """
    from ._files._project_access import checks_project_files, open_article_file

    try:
        if checks_project_files():
            with open_article_file(Path(root).resolve() / REGISTRY_RELPATH) as stream:
                data = json.load(stream)
        else:
            data = json.loads(read_below(Path(root).resolve(), REGISTRY_RELPATH))
    except (OSError, ValueError, AccessError):
        return []
    entries = data.get("bundles") if isinstance(data, dict) else None
    found = []
    for entry in entries or ():
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            continue
        pure = PurePosixPath(entry["path"])
        if pure.is_absolute() or ".." in pure.parts:
            continue
        fields = {k: entry.get(k) for k in RegisteredBundle.__dataclass_fields__}
        fields["app"] = str(fields.get("app") or "")
        fields["registered_at"] = str(fields.get("registered_at") or "")
        found.append(RegisteredBundle(**fields))
    return found


def _write_registry(root: Path, bundles: list[RegisteredBundle]) -> None:
    payload = {"schema": REGISTRY_SCHEMA, "bundles": [asdict(b) for b in bundles]}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    write_below(root.resolve(), REGISTRY_RELPATH, text.encode("utf-8"), parents=True)


def register_bundle(
    root: str | Path,
    bundle: str | Path,
    *,
    app: str,
    label: str | None = None,
    live_url: str | None = None,
    rebuild_url: str | None = None,
) -> RegisteredBundle:
    """Hand the bundle at *bundle* (inside the project *root*) to Live Paper.

    The bundle stays where the app built it; it must hold ``claims.json``.
    Registering the same path again replaces its entry and makes it the most
    recent. *live_url* / *rebuild_url* are the app's live re-check and rebuild
    endpoints for this bundle (see :class:`~scitex_live_paper.BundleContext`),
    for the host to pass on.

    Raises
    ------
    ValueError
        *bundle* is outside *root*, or holds no ``claims.json``.
    """
    if not app or not isinstance(app, str):
        raise ValueError("app must name the registering application")
    base = Path(root)
    relative = _inside(base, Path(bundle))
    if not (base / relative / "claims.json").is_file():
        raise ValueError(f"no claims.json in {base / relative}")
    entry = RegisteredBundle(
        path=relative,
        app=app,
        registered_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        label=label,
        live_url=live_url,
        rebuild_url=rebuild_url,
    )
    others = [b for b in registered_bundles(base) if b.path != relative]
    _write_registry(base, [entry, *others])
    return entry


def unregister_bundle(root: str | Path, bundle: str | Path) -> bool:
    """Forget the registration of *bundle*; True when one was removed."""
    base = Path(root)
    relative = _inside(base, Path(bundle))
    current = registered_bundles(base)
    kept = [b for b in current if b.path != relative]
    if len(kept) == len(current):
        return False
    _write_registry(base, kept)
    return True


def project_bundle_dir(root: str | Path) -> Path | None:
    """The project's bundle directory, else ``None``.

    Precedence: the registered bundles (most recent first), then the
    deprecated shared Writer folder, then :data:`PROJECT_BUNDLE_LOCATIONS`.
    Each must hold ``claims.json``; a registered bundle that no longer does is
    skipped.
    """
    base = Path(root)
    for entry in registered_bundles(base):
        candidate = entry.directory(base)
        if (candidate / "claims.json").is_file():
            return candidate
    legacy = base / LEGACY_WRITER_BUNDLE
    if (legacy / "claims.json").is_file():
        warnings.warn(
            f"{LEGACY_WRITER_BUNDLE} is deprecated: register the bundle with "
            "scitex_live_paper.register_bundle(project_root, bundle_dir, app=...)",
            DeprecationWarning,
            stacklevel=2,
        )
        return legacy
    for location in PROJECT_BUNDLE_LOCATIONS:
        candidate = base / location
        if (candidate / "claims.json").is_file():
            return candidate
    return None


__all__ = [
    "BUNDLE_MEMBERS",
    "LEGACY_WRITER_BUNDLE",
    "PROJECT_BUNDLE_LOCATIONS",
    "REGISTRY_RELPATH",
    "RegisteredBundle",
    "project_bundle_dir",
    "register_bundle",
    "registered_bundles",
    "unregister_bundle",
]

# EOF
