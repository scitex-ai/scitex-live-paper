"""Host file-page links for project files named by claims and fragments."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from ._evidence_files import ResourceError, ResourceReader

__all__ = ["host_file_links"]


def host_file_links(
    request, bundle
) -> Callable[[object], Mapping[str, str] | None] | None:
    """A ``path -> {"file", "folder"} | None`` resolver, or ``None`` without a host.

    The host app supplies ``request.live_paper_evidence_links`` (a callable
    returning its file-page URLs for a project-relative path); it names URLs
    and grants nothing. A path is linked only when it is relative and opens
    as a regular file beneath the authorized root (the host's
    ``resource_root``, else the bundle) through the same descriptor-rooted
    reader as file previews. Results are cached per resolver.
    """
    resolver = getattr(request, "live_paper_evidence_links", None)
    if resolver is None:
        return None
    context = getattr(request, "live_paper_context", None)
    root = Path(getattr(context, "resource_root", None) or bundle.root)
    resolved: dict[str, Mapping[str, str] | None] = {}

    def link(name) -> Mapping[str, str] | None:
        if not isinstance(name, str) or not name or Path(name).is_absolute():
            return None
        if name not in resolved:
            try:
                with ResourceReader(root) as reader:
                    reader.check_regular_file(name)
            except ResourceError:
                resolved[name] = None
            else:
                resolved[name] = resolver(Path(name)) or None
        return resolved[name]

    return link
