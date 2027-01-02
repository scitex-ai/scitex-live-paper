"""``ai-reviews.html``: the reviews an AI wrote of this paper, when the authors show them.

It answers whoever may read the paper: the request has passed the same resolver
as every other page. Without a record to show it is 404, as if it did not
exist. Only the owner's own server (standalone) says which named records are
missing.
"""

from __future__ import annotations

from pathlib import Path

try:
    from django.conf import settings
except ImportError as exc:
    raise ImportError("The AI reviews page requires scitex-live-paper[server]") from exc

from scitex_live_paper._renderer._ai_reviews import WRITTEN_BY_AI, read_ai_reviews, shows_ai_reviews
from scitex_live_paper._renderer._sdk_header import header_context
from scitex_live_paper._renderer.index import _jinja_env
from scitex_live_paper.bundle import BundleMissingError, BundleOutsideProjectError

from .. import services
from .._evidence_request import resource_url
from .._ja import is_japanese
from .evidence_pages import _paper_version, _response

__all__ = ["AI_REVIEWS_ENDPOINT", "ai_reviews_url", "handle_ai_reviews"]

AI_REVIEWS_ENDPOINT = "ai-reviews.html"

_WORDS = {
    "en": {"title": "AI reviews", "back": "Back to the paper", "date": "Date", "model": "Model",
           "problems": "Only you see this: some named records are not shown."},
    "ja": {"title": "AIによるレビュー", "back": "論文に戻る", "date": "日付", "model": "モデル",
           "problems": "この欄はあなただけに見えています。指定された記録の一部を表示できません。"},
}


def _root(request) -> Path | None:
    """The authorized project, else the bundle's own folder; None without a paper."""
    context = getattr(request, "live_paper_context", None)
    root = getattr(context, "resource_root", None)
    if root is not None:
        return Path(root)
    try:
        return Path(services.get_request_bundle_state(request).bundle.root)
    except (BundleMissingError, BundleOutsideProjectError, RuntimeError):
        return None


def ai_reviews_url(request) -> str:
    """The page's address for the reader's link; empty when there is nothing to show."""
    if getattr(request, "live_paper_empty_reason", None):
        return ""
    from ..._files._project_access import checks_project_files

    if checks_project_files() and not _article_reviews_available(request):
        return ""
    root = _root(request)
    return resource_url(request, AI_REVIEWS_ENDPOINT) if root is not None and shows_ai_reviews(root) else ""


def _article_reviews_available(request):
    try:
        return services.get_request_bundle_state(request).article.complete
    except (BundleMissingError, BundleOutsideProjectError):
        return False


def handle_ai_reviews(request):
    if request.method not in {"GET", "HEAD"}:
        response = _response("Method not allowed", status=405, content_type="text/plain")
        response["Allow"] = "GET, HEAD"
        return response
    root = _root(request)
    from ..._files._project_access import checks_project_files

    available = root is not None and (
        not checks_project_files() or _article_reviews_available(request)
    )
    records, problems = read_ai_reviews(root) if available else ([], [])
    if getattr(settings, "SCITEX_APP_MODE", "hub") != "standalone":
        problems = []
    if not records and not problems:
        return _response("Not found", status=404, content_type="text/plain; charset=utf-8")
    language = "ja" if is_japanese() else "en"

    def asset(name):
        return resource_url(request, "assets", name=name)

    page = _jinja_env().get_template("ai-reviews.html.j2").render(
        language=language,
        words=_WORDS[language],
        written_by_ai=WRITTEN_BY_AI[language],
        records=records,
        problems=problems,
        paper_url=resource_url(request, ""),
        css_url=asset("assets/ai-reviews.css"),
        **header_context(paper_version=_paper_version(request), asset_url=asset),
    )
    return _response(page)
