"""SciTeX Live Paper — interactive, AI-verifiable live rendering of research manuscripts.

The renderer is a **reusable component** consumed by multiple host apps
(``scitex-writer``, ``scitex-scholar``, ``scitex-hub``). The same engine
flexes for preprint, peer-reviewed, and accepted papers via the
:class:`PaperState` dataclass.

Public surface (stable):

- :class:`Bundle` / :class:`Claim` / :class:`BundleError` — bundle model
  (mirrors the upstream ``claims.json`` schema; never extends it).
- :class:`PaperState` / :data:`PaperStage` — render-time lifecycle metadata.
- :class:`BundleSource` — source abstraction (directory / Bundle instance /
  resolver callable). Hosts that already have a bundle in memory or a
  DB-backed lookup hand in a source rather than writing to disk.
- :class:`BundleContext` — per-render / per-request context the renderer
  reads (source + paper_state + api_base + options).
- :class:`RendererOptions` — display-time knobs (title, embed_mode, theme).

See README.md for the dependency graph and roadmap.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _dist_version

from . import bundle, dag, ports
from ._frontend import get_frontend_package_dir
from ._types import (
    BundleAccessDenied,
    BundleContext,
    BundleNotFound,
    BundleResolver,
    BundleResolverError,
    BundleSource,
    PaperStage,
    PaperState,
    RendererOptions,
    RendererTheme,
    ReReviewBadge,
    ReReviewStatus,
)
from ._paper_version import PaperVersion, TagRef
from .bundle import Bundle, BundleError, BundleMissingError, Claim
# Apps hand their bundles to Live Paper (no writing into its folders).
from .project_bundle import (
    RegisteredBundle,
    register_bundle,
    registered_bundles,
    unregister_bundle,
)


def _import_mount_resolver():
    """Lazy accessor for :data:`MountResolver` (avoids Django import cost)."""
    from ._django._mount import MountResolver

    return MountResolver


# Public type alias for `mount(resolver=...)`. Defined here as a
# string-then-callable so we don't pay the Django import cost just by
# importing the package — host apps that only need the library surface
# (`from scitex_live_paper import BundleContext`) don't load Django.
# When a caller actually accesses `scitex_live_paper.MountResolver`,
# Python triggers `__getattr__` below which lazy-resolves it.
# (PEP 562 — module-level `__getattr__`.)
def __getattr__(name):
    if name == "MountResolver":
        return _import_mount_resolver()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

try:
    __version__ = _dist_version("scitex-live-paper")
except PackageNotFoundError:  # source tree without an installed dist
    __version__ = "0.0.0+local"

# Hub-publisher surface — single source of truth for how live-paper
# represents itself to scitex-hub's plugin registry. Mirrors the
# 2-layer pattern landed by scitex-agentic-journal so wrapper apps
# under hub can derive their workspace UI manifest instead of
# hand-filling 30+ keys.
from ._hub_app_publisher import (
    HUB_APP_MANIFEST,
    HUB_APP_NAME,
    HUB_APP_VERSION,
    derive_wrapper_manifest,
)


def mount(resolver):
    """Build URL patterns that inject a per-request :class:`BundleContext`.

    Thin wrapper around :func:`scitex_live_paper._django._mount.mount`
    — lazy-imports Django so consumers that only need the library
    surface (``from scitex_live_paper import BundleContext, PaperState``)
    don't pay the Django import cost. Requires the ``[django]`` extra.

    Returns a 2-tuple ``(patterns, "live_paper")`` suitable for
    ``django.urls.include()``::

        from django.urls import include, path
        from scitex_live_paper import mount

        urlpatterns = [
            path("apps/live-paper/<paper_id>/",
                 include(mount(resolver=hub_resolver))),
        ]
    """
    from ._django._mount import mount as _mount  # local: lazy import

    return _mount(resolver)


__all__ = [
    "PaperVersion",
    "TagRef",
    "get_frontend_package_dir",
    "__version__",
    # bundle model — owned upstream by the claim registry that produced claims.json, mirrored here
    "Bundle",
    "BundleError",
    "BundleMissingError",
    "Claim",
    # Bundle registration (project_bundle.py)
    "RegisteredBundle",
    "register_bundle",
    "registered_bundles",
    "unregister_bundle",
    # render-time types — the reusable-component public surface
    "BundleContext",
    "BundleResolver",   # zero-arg `Callable[[], Bundle]` for `BundleSource.from_resolver`
    "MountResolver",    # request-arg `Callable[..., BundleContext]` for `mount(resolver=...)`
    "BundleSource",
    "PaperStage",
    "PaperState",
    "ReReviewBadge",
    "ReReviewStatus",
    "RendererOptions",
    "RendererTheme",
    # Resolver error hierarchy — translated to HTTP status by `mount()`
    "BundleResolverError",
    "BundleNotFound",
    "BundleAccessDenied",
    # Django mount helper (lazy-imports Django on call)
    "mount",
    # Hub-publisher surface — manifest + helper for hub-side wrappers
    "HUB_APP_MANIFEST",
    "HUB_APP_NAME",
    "HUB_APP_VERSION",
    "derive_wrapper_manifest",
    # submodules — kept for back-compat
    "bundle",
    "dag",
]
