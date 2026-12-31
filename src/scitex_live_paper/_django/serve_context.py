"""Standalone-serve bundle-context middleware (serve-defaults wiring).

Attached ONLY in the standalone ``settings.py`` MIDDLEWARE. Hub
mounts and host embeds use their own settings (or the
:func:`mount` wrapper) and are untouched by this module.

When a request arrives without ``live_paper_context`` and
``SCITEX_LIVE_PAPER_BUNDLE`` names a directory, attaches
``BundleContext(source=from_directory(...))`` so port dispatch
works in pure ``serve`` mode; :func:`services.get_request_bundle_state`
then injects the bundled default figure adapter exactly as it does
for minimal host contexts.

``SCITEX_LIVE_PAPER_PROJECT`` (``serve --project-root``) names the project
the bundle belongs to; the context then has the ``resource_root`` a host
gives, so the page reads the project's result files, settings and AI
reviews. The SDK launcher has a fixed middleware list, so the views call
:func:`attach_project_context` themselves.

Set-if-absent: resolver-built (mount/host) contexts are never
clobbered — the ``getattr`` guard leaves them alone.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from .._types import BundleContext, BundleSource

__all__ = ["LivePaperServeContextMiddleware", "attach_project_context"]

BUNDLE_ENV = "SCITEX_LIVE_PAPER_BUNDLE"
PROJECT_ENV = "SCITEX_LIVE_PAPER_PROJECT"


def attach_project_context(request: Any) -> None:
    """Give *request* the pinned bundle inside its pinned project, as a host would.

    Nothing happens when the request has a context already, or when no
    project is pinned: ``serve BUNDLE`` alone keeps to the bundle.
    """
    if getattr(request, "live_paper_context", None) is not None:
        return
    bundle, project = os.environ.get(BUNDLE_ENV), os.environ.get(PROJECT_ENV)
    if bundle and project:
        context = BundleContext(
            source=BundleSource.from_directory(bundle), resource_root=Path(project),
        )
        request.live_paper_context = context
        request._live_paper_standalone_context = context  # the local theme settings hold


class LivePaperServeContextMiddleware:
    """Attach the env-pinned bundle context when a request has none."""

    def __init__(self, get_response: Callable[..., Any]) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> Any:
        attach_project_context(request)
        if getattr(request, "live_paper_context", None) is None:
            bundle_dir = os.environ.get(BUNDLE_ENV)
            if bundle_dir:
                context = BundleContext(
                    source=BundleSource.from_directory(bundle_dir),
                )
                request.live_paper_context = context
                request._live_paper_standalone_context = context
        return self.get_response(request)
