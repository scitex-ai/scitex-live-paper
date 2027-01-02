"""Public types for the live-paper renderer's reusable-component surface.

The renderer is consumed by multiple host apps (``scitex-writer``,
``scitex-scholar``, ``scitex-hub``) — each of them embeds the same
viewer. To keep that "one viewer, used everywhere" contract clean,
the types every host imports from us live here. **Library surface
only — no behaviour change yet.** Renderers + the Django mount will
be wired through these in follow-up PRs.

Importable from the top-level package::

    from scitex_live_paper import (
        BundleSource, BundleContext, PaperState, RendererOptions,
    )

Schema authorship boundary is unchanged: the claim registry that produced claims.json owns the
claim model, ``scitex-writer`` owns the bundle layout, this package
just renders. ``PaperState`` is *render-time* state — what label to
show in the header, which re-verify commit to pin against — not a
claim-model extension.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    Optional,
    Union,
)

from ._paper_version import PaperVersion, TagRef

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from .bundle import Bundle
    from .ports._registry import Registry

__all__ = [
    "PaperStage",
    "PaperState",
    "BundleSource",
    "BundleContext",
    "RendererOptions",
    "ReReviewStatus",
    "ReReviewBadge",
    # Resolver error hierarchy — raised by host-supplied resolvers and
    # caught by `mount(resolver=...)` to map to the right HTTP status.
    "BundleResolverError",
    "BundleNotFound",
    "BundleAccessDenied",
]


# ──────────────────────────────────────────────────────────────────
# Resolver error hierarchy — host-raised, mount-translated
# ──────────────────────────────────────────────────────────────────


class BundleResolverError(Exception):
    """Base class for errors a host-supplied resolver may raise.

    Caught by :func:`scitex_live_paper.mount` (and its underlying
    ``_django._mount.mount``) to translate to a clean HTTP status
    instead of leaking a 500 + traceback. Hosts subclass to signal
    specific failure modes; the mount layer maps each subclass to the
    documented status code.

    Distinct from :class:`scitex_live_paper.BundleError` — that's a
    bundle-LOAD error (raised by ``bundle.load()`` when the bundle
    directory layout is invalid). A resolver may catch ``BundleError``
    internally and re-raise as ``BundleNotFound`` if the loading
    failure means "this paper doesn't exist on this host". The two
    error families never mix at the public surface.

    Subclass-to-HTTP-status table (see :func:`._django._mount.mount`):

    ===========================  ========
    Exception                    Status
    ===========================  ========
    :class:`BundleNotFound`           404
    :class:`BundleAccessDenied`       403
    :class:`BundleResolverError`      500
    ===========================  ========

    Any subclass NOT in the table falls back to ``500`` (last-resort).
    Non-``BundleResolverError`` exceptions raised by the resolver
    propagate unchanged — Django's default 500 handler renders them.
    """


class BundleNotFound(BundleResolverError):
    """The requested bundle does not exist on this host.

    Mapped to HTTP ``404`` by :func:`mount`. The resolver raises this
    when the URL kwargs (e.g. ``paper_id``) don't match any bundle
    the host knows about.

    The viewer page shows a friendly empty state instead (HTTP 200).
    A host that knows the reader's next step says so, in its own words:

    - ``title`` -- the empty state's heading (default: "No paper yet");
    - ``action_label`` + ``action_url`` -- one primary button. The URL
      must be a same-origin path (``/...``); anything else is dropped.

    The exception message is the empty state's explanation line.
    """

    def __init__(
        self,
        message: str = "",
        *,
        title: str = "",
        action_label: str = "",
        action_url: str = "",
    ) -> None:
        super().__init__(message)
        self.title = title
        self.action_label = action_label
        self.action_url = action_url if _is_same_origin_path(action_url) else ""


def _is_same_origin_path(url: str) -> bool:
    """``/path`` but not ``//host`` or ``/\\host`` (protocol-relative)."""
    return (
        isinstance(url, str)
        and url.startswith("/")
        and not url.startswith(("//", "/\\"))
    )


class BundleAccessDenied(BundleResolverError):
    """The requesting user is not authorised to access this bundle.

    Mapped to HTTP ``403`` by :func:`mount`. The resolver raises this
    when authentication succeeded but the user's permissions don't
    cover the requested bundle (e.g. project-scoped access in
    scitex-hub).
    """


# ──────────────────────────────────────────────────────────────────
# PaperState — render-time paper lifecycle stage
# ──────────────────────────────────────────────────────────────────


#: The five lifecycle stages the renderer flexes for. Authored upstream
#: (in the bundle's ``state.yaml`` once that lands in PR #5) or
#: supplied by the host app at mount/render time. Host override wins.
PaperStage = Literal[
    "draft",  # writer's editable preview — no badge, claims in-flux
    "preprint",  # public preprint — claims vs HEAD
    "in_review",  # under review at <journal> — claims pinned
    "accepted",  # green/orange/red badge, re-verify vs pinned_commit
    "published",  # <journal> · DOI <doi>, full status
]


@dataclass(frozen=True)
class PaperState:
    """Render-time lifecycle metadata for a single paper.

    Drives header label, verification badge visibility, and the commit
    the re-verify button targets (M2). Defaults to ``"preprint"`` so
    the renderer is operator-friendly when a host forgets to specify.
    """

    stage: PaperStage = "preprint"
    journal: str | None = None
    doi: str | None = None
    accepted_at: str | None = None  # ISO-8601
    pinned_commit: str | None = None
    version: str | None = None  # the paper's own version label, e.g. "paper-v0.1"
    built_at: str | None = None  # ISO-8601 date the bundle was built
    #: The paper's version record (``paper-version/2``) when ``state.yaml``
    #: carries one under ``paper_version:``; see :mod:`._paper_version`.
    paper_version: PaperVersion | None = None

    def reader_notice(self) -> str | None:
        """One line telling a reader what this version of the paper is.

        Shown above the manuscript for a paper that has not passed peer
        review (``draft``, ``preprint``, ``in_review``), with the paper's
        ``version`` and ``built_at`` date when the bundle states them. None
        from ``accepted`` onward: the header label says it there.
        """
        status = {
            "draft": "Work in progress",
            "preprint": "Preprint",
            "in_review": "Under review",
        }.get(self.stage)
        if status is None:
            return None
        parts = [status, "Not peer-reviewed"]
        if self.version:
            parts.append(self.version)
        if self.built_at:
            parts.append(f"built {self.built_at[:10]}")
        return " · ".join(parts)

    def header_label(self) -> str:
        """Operator-facing label for the page header.

        Renderers use this as the canonical short string ("Preprint",
        "Accepted by Nature", etc.). Hosts may override entirely via
        ``RendererOptions.title``.
        """
        if self.stage == "draft":
            return "Draft"
        if self.stage == "preprint":
            return "Preprint"
        if self.stage == "in_review":
            return f"Under Review at {self.journal}" if self.journal else "Under Review"
        if self.stage == "accepted":
            return f"Accepted by {self.journal}" if self.journal else "Accepted"
        if self.stage == "published":
            parts = [self.journal] if self.journal else []
            if self.doi:
                parts.append(f"DOI: {self.doi}")
            return " · ".join(parts) if parts else "Published"
        # Defensive — Literal exhaustiveness is enforced by the type system,
        # so this branch only fires if a future stage is added.
        return self.stage  # pragma: no cover

    @property
    def show_verification_badge(self) -> bool:
        """Verification badge is visible from ``accepted`` onward."""
        return self.stage in {"accepted", "published"}

    @property
    def re_verify_enabled(self) -> bool:
        """Re-verify is M2 surface; gated on a pinned commit being available."""
        return (
            self.stage in {"accepted", "published"} and self.pinned_commit is not None
        )


# ──────────────────────────────────────────────────────────────────
# BundleSource — abstraction over where the bundle bytes live
# ──────────────────────────────────────────────────────────────────


# What a "bundle provider" callable returns when invoked. The contract
# is "give me a Bundle"; the resolver may load lazily, fetch from a
# DB, or unpack from S3 — the renderer doesn't care.
#
# NOT TO BE CONFUSED with :data:`scitex_live_paper.MountResolver`,
# which is a request-arg callable (``Callable[..., BundleContext]``)
# passed to :func:`mount`. The two live at different layers:
#
# - ``BundleResolver`` (zero-arg) → handed to
#   :meth:`BundleSource.from_resolver`. Per-bundle, deferred IO.
# - ``MountResolver`` (request-arg) → handed to :func:`mount`.
#   Per-request, builds the whole :class:`BundleContext`.
#
# The naming clash with ``_django._mount.BundleResolver`` (a deprecated
# alias to ``MountResolver``) is documented at
# `_django/_mount.py`; this constant predates that alias.
BundleResolver = Callable[[], "Bundle"]


@dataclass(frozen=True)
class BundleSource:
    """A source the renderer can load a :class:`Bundle` from.

    Three constructors, chosen to fit each host app's reality:

    - :meth:`from_directory` — local filesystem path (CLI / standalone server / fixture tests).
    - :meth:`from_bundle` — an already-loaded :class:`Bundle` instance (writer's in-memory editor).
    - :meth:`from_resolver` — a callable that returns a :class:`Bundle` on demand
      (hub/scholar DB-backed lookups, multi-tenant resolution).

    Exactly one of the three slots is populated; the others are ``None``.
    Hosts that need their own loading semantics build a resolver and
    hand it in — the renderer never reaches back into host internals.
    """

    directory: Path | None = None
    bundle: Bundle | None = None
    resolver: BundleResolver | None = None

    # ── Constructors ──────────────────────────────────────────────

    @classmethod
    def from_directory(cls, path: str | Path) -> BundleSource:
        """Source backed by a local filesystem bundle directory."""
        return cls(directory=Path(path).expanduser().resolve())

    @classmethod
    def from_bundle(cls, bundle: Bundle) -> BundleSource:
        """Source backed by an already-loaded :class:`Bundle`.

        Used by host apps that maintain their own bundle in memory
        (e.g. writer's editor) and want to render without round-tripping
        through disk.
        """
        return cls(bundle=bundle)

    @classmethod
    def from_resolver(cls, resolver: BundleResolver) -> BundleSource:
        """Source backed by a callable that returns a :class:`Bundle` on demand.

        The resolver is invoked once per :meth:`load`. Hosts can wrap
        DB lookups, S3 fetches, or in-memory caches behind this surface.
        """
        return cls(resolver=resolver)

    # ── Resolution ────────────────────────────────────────────────

    def load(self, *, inside: Path | None = None) -> Bundle:
        """The :class:`Bundle` this source points at.

        A directory is loaded (:func:`bundle.load`; *inside* is its project,
        which a host must name), a bundle returned, a resolver called.

        Raises
        ------
        ValueError
            If the source is empty (constructed via ``__init__`` with
            no fields populated — use a constructor).
        """
        # Local import to dodge circulars — bundle imports nothing
        # from this module, but this module re-exports through __init__.
        from . import bundle as bundle_module

        if self.directory is not None:
            return bundle_module.load(self.directory, inside=inside)
        if self.bundle is not None:
            return self.bundle
        if self.resolver is not None:
            return self.resolver()
        raise ValueError(
            "BundleSource has no populated slot — construct via "
            "BundleSource.from_directory / from_bundle / from_resolver."
        )

    @property
    def kind(self) -> Literal["directory", "bundle", "resolver", "empty"]:
        """Which constructor produced this source — handy for logging + tests."""
        if self.directory is not None:
            return "directory"
        if self.bundle is not None:
            return "bundle"
        if self.resolver is not None:
            return "resolver"
        return "empty"


# ──────────────────────────────────────────────────────────────────
# BundleContext — per-render bundle + state + display options
# ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class BundleContext:
    """Per-render / per-request context the renderer reads.

    A host app constructs this and hands it to the renderer (library
    mode) or the Django mount (via ``request.live_paper_context``,
    set by the ``mount(resolver=...)`` middleware that PR #2 will add).

    Renderers that need the bundle bytes call :meth:`load` on the
    source; renderers that need only metadata read ``paper_state``
    directly without forcing a load.
    """

    source: BundleSource
    paper_state: PaperState = field(default_factory=PaperState)
    api_base: str = "/api/"
    options: RendererOptions = field(default=None)  # type: ignore[assignment]
    #: M4 paper-level re-review verdict — fed by
    #: ``scitex-agentic-journal`` at mount time and surfaced through
    #: ``bundle-info`` to the SPA. ``None`` → SPA hides the badge.
    re_review_badge: ReReviewBadge | None = None
    #: Injected port adapters for ``api/port/...`` dispatch. Hosts
    #: hand a populated :class:`ports.Registry` inside the
    #: resolver-built context — ``mount()`` needs no signature
    #: change. ``None`` → port endpoints 404 ("no adapters registered").
    renderers: Registry | None = None
    #: Optional provider-neutral evidence snapshot supplied by the authorized host.
    evidence_report: Mapping[str, Any] | None = None
    #: Authorized root for manuscript resources: the project. A host must name
    #: it for a directory source; a local server's default is the bundle root.
    #: Report metadata never supplies filesystem authority.
    resource_root: Path | None = None
    #: Where the paper stands against its repository's tags, as the host
    #: describes it (``paper-version/1``, :mod:`._paper_version`): a
    #: :class:`PaperVersion` or the plain record. ``None`` → the host keeps no
    #: version history; the reader falls back to the bundle's ``state.yaml``.
    paper_version: Any = None
    #: Live verification (``api/live-status``, ``evidence.live_check``):
    #: ``live_url`` (GET) has the provider rewrite its live report; ``rebuild_url``
    #: (POST) builds a NEW version; ``live_check_triggers``: when to re-check;
    #: ``live_check_levels``: levels 1-4 the 再確認 button may ask for (default 1, 2).
    rebuild_url: str | None = None
    live_url: str | None = None
    live_check_triggers: tuple[str, ...] | None = None
    live_check_levels: tuple[int, ...] | None = None
    #: Optional SDK Place rules for files in this project. Hosts can also
    #: register their rules with the SDK centrally.
    file_places: tuple[Any, ...] = ()

    def __post_init__(self) -> None:
        if self.paper_version is not None and not isinstance(
            self.paper_version, PaperVersion
        ):
            object.__setattr__(
                self, "paper_version", PaperVersion.from_mapping(self.paper_version)
            )
        # ``RendererOptions`` carries renderer-display knobs; default to
        # an empty options object so hosts can construct minimally.
        if self.options is None:
            # frozen-dataclass workaround
            object.__setattr__(self, "options", RendererOptions())

    def load_bundle(self) -> Bundle:
        """Materialise the underlying :class:`Bundle`, read inside ``resource_root``."""
        return self.source.load(inside=self.resource_root)


# ──────────────────────────────────────────────────────────────────
# ReReviewBadge — M4 paper-level re-review status (from agentic-journal)
# ──────────────────────────────────────────────────────────────────


#: The four lifecycle stages the paper-level re-review badge flexes for.
#: Authored by ``scitex-agentic-journal`` (post-review verdict) and
#: handed in via :class:`BundleContext.re_review_badge`. Distinct from
#: the *per-claim* status (carried in ``claims.json``).
ReReviewStatus = Literal[
    "verified",  # green — agentic re-review found no issues
    "concerns",  # amber — re-review flagged caveats / weaknesses
    "contradicted",  # red — re-review contradicted at least one claim
    "stale",  # grey — no recent re-review (default until first run)
]


@dataclass(frozen=True)
class ReReviewBadge:
    """Paper-level re-review verdict fed by ``scitex-agentic-journal``.

    Distinct from :class:`PaperState` (lifecycle stage owned by this
    package's render-time metadata) and from each claim's per-status
    verification chip (carried upstream in ``claims.json``). This badge
    summarises the agentic re-review pass *at the paper level* — a
    single rolled-up verdict the operator sees above the claims sidebar.

    Hosts inject the badge per-request via
    :attr:`BundleContext.re_review_badge`. Absent → the SPA hides the
    badge entirely (no implicit "stale" rendering — drafts and
    pre-acceptance papers don't need a re-review summary).

    Attributes
    ----------
    status
        One of :data:`ReReviewStatus`.
    last_reviewed_at
        ISO-8601 UTC timestamp of the most recent re-review pass.
    reviewer
        Free-form identifier for who ran the pass — an agent name
        (``"agentic-journal-v3"``) or a human reviewer id.
    log_url
        Optional link to the agentic-journal re-review log entry so
        the operator can click through for the full transcript.
    notes
        Optional short operator-facing note (typically a one-line
        summary of the verdict).
    """

    status: ReReviewStatus
    last_reviewed_at: str | None = None
    reviewer: str | None = None
    log_url: str | None = None
    notes: str | None = None


# ──────────────────────────────────────────────────────────────────
# RendererOptions — display-time knobs
# ──────────────────────────────────────────────────────────────────


#: Visual themes the SPA shell supports. ``"auto"`` follows the host's
#: ``prefers-color-scheme`` media query; explicit values pin one theme.
RendererTheme = Literal["auto", "light", "dark"]


@dataclass(frozen=True)
class RendererOptions:
    """Display-time renderer knobs hosts can pass at render/mount time.

    All optional; defaults reproduce the M1 standalone behaviour.

    Attributes
    ----------
    title
        Page title override. ``None`` → derive from ``PaperState.header_label()``.
    embed_mode
        ``True`` strips the full-page chrome (header + nav) and emits a
        bare ``<div id="live-paper-root">`` for iframe / component embeds.
        Wiring lands in PR #3.
    theme
        Visual theme — ``"auto"`` (default), ``"light"``, or ``"dark"``.
    extra
        Free-form mapping for host-app-specific knobs (e.g. analytics IDs).
        Renderers ignore unknown keys; hosts can use it to flow data
        through to their own templates without our explicit schema.
    """

    title: str | None = None
    embed_mode: bool = False
    theme: RendererTheme = "auto"
    extra: Mapping[str, Any] = field(default_factory=dict)
