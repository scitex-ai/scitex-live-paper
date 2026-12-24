"""File names of what the reader downloads: ``<project>_<date>_<commit>.<ext>``.

The project is the last part of the request's ``?project=`` (``owner/slug`` ->
``slug``); the date and commit are the paper's version as the reader shows it
(:func:`scitex_live_paper._paper_version.resolve_paper_version`: the host's
record, else the bundle's ``state.yaml``). Without a recorded commit the paper
is a work in progress (``wip``); without a date, the day of the download
(UTC). Only ASCII letters, digits, ``-``, ``_`` and ``.`` reach the name.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from scitex_live_paper._paper_version import resolve_paper_version

__all__ = ["snapshot_name"]

_UNSAFE = re.compile(r"[^A-Za-z0-9_.-]+")


def _clean(text: str) -> str:
    return _UNSAFE.sub("-", text).strip(".-")


def snapshot_name(request, extension: str, part: str = "", bundle=None) -> str:
    """``<project>_<date>_<commit>[_<part>].<extension>`` for *request*'s paper."""
    project = (request.GET.get("project") or "").rstrip("/").rsplit("/", 1)[-1]
    context = getattr(request, "live_paper_context", None)
    try:
        version = resolve_paper_version(
            getattr(context, "paper_version", None),
            getattr(bundle, "paper_state", None),
            getattr(bundle, "root", None),
        )
    except ValueError:  # a malformed record names nothing
        version = None
    date = version.day() if version is not None else ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    commit = version.short_commit if version is not None else None
    stated = getattr(getattr(bundle, "paper_state", None), "paper_version", None)
    if commit is None and version is not None and stated is not None and version.on_tag:
        commit = version.tag  # the version the paper states of itself
    commit = commit or "wip"
    stem = "_".join(
        item
        for item in (_clean(project) or "paper", date, _clean(commit), _clean(part))
        if item
    )
    return f"{stem}.{extension}"
