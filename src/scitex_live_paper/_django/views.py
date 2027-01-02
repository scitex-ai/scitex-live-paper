"""Views for the live-paper Django app.

Three surfaces:

- ``viewer_page`` — renders the SPA shell template with a ``data-api-base``
  attribute the frontend reads at boot.
- ``api_dispatch`` — single catch-all that looks the ``endpoint`` up in
  the ``HANDLERS`` registry. Unknown endpoints → JSON 404.
- ``doi_landing`` — M5 foundational slice. Render the viewer when the
  pinned bundle's ``paper_state.doi`` matches the URL DOI, else 404.

Handlers take ``(request)`` and return a JSON-serialisable mapping, which
this dispatcher wraps in a ``JsonResponse``. The bundle they read is
pinned per-process by ``SCITEX_LIVE_PAPER_BUNDLE`` env (set by
``_server.serve``) and cached behind ``services.get_bundle_state``.

The whole shape mirrors ``scitex_writer._django`` (which mirrors
``figrecipe._django``): one SPA shell + one dispatcher + a HANDLERS dict.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from functools import wraps
from pathlib import Path
from typing import Any

import scitex_logging as slogging

try:
    from django.conf import settings
    from django.contrib.staticfiles import finders
    from django.http import (
        HttpResponse,
        HttpResponseBase,
        HttpResponseNotFound,
        JsonResponse,
    )
    from django.template.loader import render_to_string
    from django.views.decorators.csrf import csrf_exempt, csrf_protect
except ImportError as exc:  # django absent — the [server]-gated GUI capability only
    raise ImportError(
        "scitex_live_paper._django.views needs Django, which is not installed. "
        "Install the optional stack: pip install 'scitex-live-paper[server]'"
    ) from exc

from scitex_sdk.host import AccessError, CapabilityUnavailable
from scitex_sdk.turns import PdfBusy, pdf_busy_body

from scitex_live_paper.ports._registry import PortNotFound

from .._files._project_access import (
    GUEST_PAPER_UNAVAILABLE,
    article_file_scope,
    checks_project_files,
    is_article_guest,
)
from .._paper_version import (
    recorded_paper_version,
    resolve_paper_version,
    version_context,
)
from ..bundle import BundleMissingError, BundleOutsideProjectError
from . import services
from ._evidence_files import ResourceError
from ._evidence_request import manuscript_url
from ._ja import localize_page_context
from ._reader_style import hosted_theme, standalone_theme
from .handlers import HANDLERS
from .handlers.ai_reviews import ai_reviews_url
from .handlers.ports import handle_port
from .serve_context import attach_project_context


def _package_version() -> str:
    """Installed leaf version for the AppHeader badge (stats pattern)."""
    import scitex_live_paper

    return getattr(scitex_live_paper, "__version__", "0.0.0+local")


log = slogging.getLogger(__name__)

# Surfaces the handlers are allowed to return. ``HttpResponse`` instances
# pass through untouched; mappings get wrapped in ``JsonResponse``.
HandlerReturn = Any
HandlerFn = Callable[..., HandlerReturn]


# Truthy query-string values for ``?embed=...``. Anything outside this set
# (or absence of the param) leaves the standalone chrome in place.
_EMBED_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _is_embed_mode(request) -> bool:
    """Whether the request asks for the chrome-less embed shell.

    Selection lever for PR #3: query string ``?embed=1`` (also accepts
    ``true`` / ``yes`` / ``on``, case-insensitive). PR #2's
    ``mount(resolver=...)`` middleware will additionally let hosts set
    ``BundleContext.options.embed_mode=True`` to flip the same switch
    without needing a query string.
    """
    raw = request.GET.get("embed")
    if raw is None:
        return False
    return raw.strip().lower() in _EMBED_TRUTHY


def _standalone_bundle(request, context) -> Path | None:
    if getattr(settings, "SCITEX_APP_MODE", "hub") != "standalone":
        return None
    if context is not None:
        if context is getattr(request, "_live_paper_standalone_context", None):
            return context.source.directory
        return None
    # The SDK launcher supplies its own middleware and the pinned bundle env.
    try:
        return services.resolve_bundle_path()
    except RuntimeError:
        return None


def _article_file_access(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        with article_file_scope(request) as hosted:
            if not hosted:
                return view(request, *args, **kwargs)
            try:
                response = view(request, *args, **kwargs)
            except AccessError as error:
                response = JsonResponse({"error": str(error)}, status=error.status)
            except CapabilityUnavailable as error:
                response = JsonResponse({"error": str(error)}, status=503)
            response["Cache-Control"] = "private, no-store"
            return response

    return wrapped


@_article_file_access
def viewer_page(request) -> HttpResponse:
    """Render the SPA shell.

    Two template variants:

    - ``live_paper/viewer.html`` — full standalone page with header
      chrome (subtitle, claim-model boundary callout, status pre block).
    - ``live_paper/viewer_embed.html`` — minimal page with no chrome.
      Used when host apps iframe the viewer into their own chrome.

    Embed shell is selected when ``?embed=1`` is on the URL **or** when
    ``request.live_paper_context.options.embed_mode`` is True (PR #2's
    ``mount(resolver=...)`` injection).

    When ``request.live_paper_context`` is set:

    - ``context.api_base`` overrides the default ``/api/`` prefix so
      the SPA's fetch calls hit the host-mounted endpoint.
    - ``context.options.embed_mode=True`` flips to the embed shell
      even without ``?embed=1`` on the URL.

    Both variants carry ``data-api-base`` on the root element so the
    SPA boots identically; the embed shell additionally sets
    ``data-embed-mode="1"`` so the JS can suppress in-app chrome the
    host doesn't want.

    Empty state: when the mount wrapper could not resolve a bundle
    (``request.live_paper_empty_reason`` set, no context), the shell
    still renders (HTTP 200) with ``data-empty-reason`` on the root
    element, and the SPA shows the friendly empty state instead of
    booting RPCs against a bundle that isn't there.
    """
    if not getattr(request, "live_paper_empty_reason", None):
        attach_project_context(request)
    context = getattr(request, "live_paper_context", None)
    if context is not None and is_article_guest():
        try:
            services.get_request_bundle_state(request)
        except BundleMissingError:
            return JsonResponse({"error": GUEST_PAPER_UNAVAILABLE}, status=404)
    embed = _is_embed_mode(request) or (
        context is not None and context.options.embed_mode
    )
    template = "live_paper/viewer_embed.html" if embed else "live_paper/viewer.html"

    if context is not None and context.api_base:
        # Templates render ``/{{ api_base }}`` so api_base should be
        # the post-leading-slash portion. Hosts often pass ``/foo/api/``
        # — strip the leading slash so the template doesn't double it.
        api_base = context.api_base.lstrip("/")
    else:
        api_base = "api/"

    # A trusted host resolver may bind an authorized request-local SDK view.
    # It is display context only; resource GETs do not remember navigation.
    view_selection = getattr(request, "live_paper_view_selection", None)
    standalone_bundle = _standalone_bundle(request, context)
    theme = context.options.theme if context is not None else "auto"
    if theme not in ("light", "dark"):
        theme = (
            standalone_theme(standalone_bundle)
            if standalone_bundle is not None
            else hosted_theme(request, view_selection)
        )
    # Host guidance for the empty state (BundleNotFound title / action).
    guidance = getattr(request, "live_paper_empty_guidance", None) or {}
    # The lines the server composes (version, stage) in the shell's language.
    html = render_to_string(
        template,
        localize_page_context({
            "api_base": api_base,
            "scoped_zoom_available": bool(
                finders.find("scitex_sdk/ui/js/utils/scoped-zoom.js")
            ),
            # SDK shell slots (standalone_shell.html): tab title +
            # app identity. All other shell slots carry defaults.
            "app_label": "SciTeX Live Paper",
            "app_name": "live-paper",
            "shell_theme_default": (
                theme if standalone_bundle is not None and theme != "auto" else "system"
            ),
            "reader_theme": (
                theme
                if theme != "auto" and (embed or standalone_bundle is None)
                else ""
            ),
            "panes": {"ai": "unused", "files": "unused", "viewer": "unused"},
            # Canonical AppHeader identity (stats pattern): product
            # name + installed version, read off the package at call
            # time so the header never drifts from the release.
            "app_version": _package_version(),
            # Empty-state handoff from the mount wrapper (missing
            # bundle): the SPA reads this off the root dataset and
            # renders guidance instead of booting RPCs. Empty string
            # when a bundle resolved — the attribute is always
            # present so the contract is stable.
            "empty_reason": getattr(request, "live_paper_empty_reason", None) or "",
            "empty_title": guidance.get("title") or "",
            "empty_action_label": guidance.get("action_label") or "",
            "empty_action_url": guidance.get("action_url") or "",
            "view_scope": getattr(view_selection, "scope", None),
            "view_project": getattr(view_selection, "id", None) or "",
            "open_with_url": getattr(request, "live_paper_open_with_url", ""),
            "manuscript_url": manuscript_url(request, inline=True),
            "ai_reviews_url": ai_reviews_url(request),
            "project_tools_url": getattr(request, "live_paper_project_tools_url", ""),
            "stage_notice": _stage_notice(request),
            "stage_notice_at": _stage_notice_at(request),
            "stage_tags": _stage_tags(request),
            **_paper_version(request),
        }),
        request=request,
    )
    return HttpResponse(html)


def _stage_tags(request) -> list:
    """The paper's tags with their dates, newest first, for the list under the label."""
    version = _shown_version(request)
    return list(version.tags) if version is not None else []


def _shown_version(request):
    """The version record the host or the bundle states in full; ``None`` when neither does.

    The same one as in the header (:func:`_paper_version`), so that the lines of a
    page cannot name two versions.
    """
    bundle = _loaded_bundle(request)
    context = getattr(request, "live_paper_context", None)
    return recorded_paper_version(
        getattr(context, "paper_version", None),
        getattr(bundle, "paper_state", None),
        getattr(bundle, "root", None),
    )


def _stage_notice(request) -> str:
    """The paper's one version line, shown wherever the reader shows its stage.

    When the bundle states its version in full, or the host describes it from
    its repository's tags (``BundleContext.paper_version``), the line
    is that version: "v1.2.0", "v1.2.0 + 3 changes (work in progress)" or
    "Work in progress (no version tag)". Otherwise the bundle's own notice
    ("Work in progress · Not peer-reviewed · ...") below.

    Only for a bundle that states its lifecycle in ``state.yaml``: a bundle
    that says nothing gets no notice rather than an assumed stage. Read from
    an in-memory or directory bundle; a resolver-backed source is not
    loaded twice for this line.
    """
    version = _shown_version(request)
    if version is not None:
        return version.label()
    bundle = _loaded_bundle(request)
    if bundle is None or not bundle.stage_stated:
        return ""
    return bundle.paper_state.reader_notice() or ""


def _stage_notice_at(request) -> str:
    """The moment whose day :func:`_stage_notice` names, as recorded; "" for none or a day alone."""
    version = _shown_version(request)
    if version is not None:
        return version.moment_with_time()
    bundle = _loaded_bundle(request)
    built_at = getattr(getattr(bundle, "paper_state", None), "built_at", None) or ""
    return built_at if len(built_at) > len("2026-12-24") else ""


def _loaded_bundle(request):
    """The context's bundle when it is cheap to read (in-memory or directory).

    A resolver-backed source is not loaded twice for the page's version
    lines; a bundle error is the API's to report, so the page stays up.
    Without a context (``scitex-live-paper serve``) it is the pinned bundle,
    as for the API.
    """
    context = getattr(request, "live_paper_context", None)
    source = getattr(context, "source", None)
    if context is not None and (source is None or source.resolver is not None):
        return None
    try:
        if source is not None:
            return services.get_request_bundle_state(request).bundle
        return services.get_bundle_state().bundle
    except Exception:  # noqa: BLE001 — the API reports bundle errors; the page stays up
        return None


def _paper_version(request) -> dict:
    """The paper's own version for the header, the evidence pane and ``<meta>``.

    What the bundle states in full first, beside the host's record; else that
    record, the bundle's short ``version``, the commit its sources were at;
    "version unknown" when none states it (see :mod:`.._paper_version`).
    """
    context = getattr(request, "live_paper_context", None)
    record = getattr(context, "paper_version", None)
    bundle = _loaded_bundle(request)
    return version_context(
        resolve_paper_version(
            record, getattr(bundle, "paper_state", None), getattr(bundle, "root", None)
        )
    )


#: The endpoints whose POST writes into the bundle.
WRITING_ENDPOINTS = frozenset({"api/comments", "api/event-log"})


@csrf_exempt
@_article_file_access
def api_dispatch(request, endpoint: str) -> HttpResponse:
    """Dispatch ``GET /<endpoint>`` (and POST) to the matching handler.

    Returns a clean JSON 404 when the endpoint is not registered — this
    keeps the unknown-endpoint contract explicit so the M2 / M3 wiring
    can rely on it.

    ``api/port/<port>/<target>`` bypasses :data:`HANDLERS` and
    delegates to the injected adapters — unknown ports, missing
    registries, and unknown targets all 404 via
    :class:`PortNotFound`.
    """
    attach_project_context(request)
    if endpoint == "api/port" or endpoint.startswith("api/port/"):
        rest = endpoint[len("api/port/") :]
        parts = rest.split("/", 1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            return JsonResponse(
                {"error": f"malformed port endpoint: {endpoint}"},
                status=404,
            )
        port, target = parts
        try:
            return JsonResponse(handle_port(request, port, target))
        except AccessError as exc:
            return JsonResponse({"error": str(exc)}, status=exc.status)
        except CapabilityUnavailable as exc:
            return JsonResponse({"error": str(exc)}, status=503)
        except PortNotFound as exc:
            # PortNotFound is a KeyError: str(exc) would add an extra
            # layer of quotes around the message.
            message = exc.args[0] if exc.args else str(exc)
            return JsonResponse({"error": message}, status=404)
        except Exception as exc:
            log.exception("[live-paper] port %s raised", endpoint)
            return JsonResponse({"error": "Article response failed" if checks_project_files() else str(exc)}, status=500)

    handler: HandlerFn | None = HANDLERS.get(endpoint)
    if handler is None:
        return JsonResponse(
            {"error": f"unknown endpoint: {endpoint}"},
            status=404,
        )

    if endpoint in WRITING_ENDPOINTS and request.method == "POST":
        # What writes into the bundle honors the host/session CSRF policy.
        handler = csrf_protect(handler)

    try:
        payload = handler(request)
        # Accept the abstract HttpResponseBase so StreamingHttpResponse
        # subclasses (in particular FileResponse, used by the PDF
        # handler for byte streaming) pass through too — the previous
        # narrow HttpResponse check rejected them.
        if isinstance(payload, HttpResponseBase):
            return payload
        if not isinstance(payload, Mapping):
            # Loud, named error — never let a handler quietly return a
            # list/None/str and have the operator chase a bare TypeError
            # from deep inside django.http.response.
            raise TypeError(
                f"handler for {endpoint!r} must return a Mapping or "
                f"HttpResponse, got {type(payload).__name__}"
            )
        return JsonResponse(payload)
    except BundleMissingError as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except BundleOutsideProjectError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ResourceError as exc:
        return JsonResponse(exc.payload(), status=exc.status)
    except PdfBusy as exc:
        return JsonResponse(
            pdf_busy_body(exc),
            status=exc.status,
            headers={"Cache-Control": "private, no-store"},
        )
    except AccessError as exc:
        return JsonResponse({"error": str(exc)}, status=exc.status)
    except CapabilityUnavailable as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    except Exception as exc:
        log.exception("[live-paper] handler %s raised", endpoint)
        return JsonResponse({"error": "Article response failed" if checks_project_files() else str(exc)}, status=500)


@_article_file_access
def doi_landing(request, doi: str) -> HttpResponse:
    """Render the viewer if the request's bundle is pinned to ``doi``.

    **M5 foundational slice** — canonical DOI-keyed URL surface. The
    route is ``doi/<path:doi>/`` so a DOI like ``10.1000/foo.bar/v2``
    (suffix with slashes — perfectly legal per the DOI handbook)
    matches without manual URL escaping.

    Resolution priority (delegates to
    :func:`services.get_request_bundle_state`):

    1. ``request.live_paper_context`` (mount path) — host's resolver
       owns DOI routing decisions; this view just renders the bundle
       the resolver returned.
    2. Env-pinned ``SCITEX_LIVE_PAPER_BUNDLE`` (standalone path).

    Comparison: ``state.bundle.paper_state.doi == doi`` (exact match).
    DOI case-sensitivity follows the DOI handbook's case-preserving
    rule for the foundational slice; richer resolution (case-folding,
    prefix normalisation, CrossRef lookup) is deferred until operator
    confirms M5 shape.

    Non-matching DOI → 404 with a short body naming the requested
    DOI. Missing bundle → 404 with the same body shape (no traceback
    leak; the "we couldn't find a bundle for this DOI" answer is the
    same regardless of why).

    On match: delegates to :func:`viewer_page` so the rendered HTML
    is byte-identical to a direct ``/`` viewer hit. That means the
    SPA boot, ``?embed=1`` switch, ``data-api-base`` attribute and
    ``BundleContext`` plumbing all work unchanged — the DOI URL is
    purely an alternate entry point.
    """
    attach_project_context(request)
    try:
        state = services.get_request_bundle_state(request)
    except (RuntimeError, BundleOutsideProjectError, AccessError, CapabilityUnavailable):
        # No env-pinned bundle and no mount context — give the same
        # 404 answer as a DOI mismatch. The operator-facing message
        # is intentionally the same so we don't leak whether ANY
        # bundle is configured at this server vs whether THIS DOI is.
        return HttpResponseNotFound(f"no bundle pinned to DOI {doi!r}")

    pinned_doi = state.bundle.paper_state.doi
    if pinned_doi != doi:
        return HttpResponseNotFound(f"no bundle pinned to DOI {doi!r}")

    return viewer_page(request)


def _read_body_json(request) -> Mapping[str, Any]:
    """Lenient body parser exposed for handlers that need POST input.

    Unused by the M1 skeleton's two handlers, but the contract lives here
    so M2 handlers (which DO take body input) inherit a stable shape.
    """
    if not request.body:
        return {}
    try:
        return json.loads(request.body)
    except json.JSONDecodeError:
        return {}
