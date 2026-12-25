"""The page of an app where a claim's number was made (claim field ``source_page``).

``"source_page": {"url": "/apps/forms/runs/4f/?answer=q1:up", "label": "…"}`` lets a
reader go on from the evidence to what the app shows of it, for example the scanned
forms behind a count. It names an address and grants nothing: the app decides who
may read its page. Live Paper has not checked what stands there, and the page says so
by naming the app beside the button.

The address is judged as a browser reads it, not by its text: ``/apps/../admin`` and
``/apps/%2e%2e/admin`` leave ``/apps/``, and ``/\\host`` names another site. Whatever a
browser would rewrite before reading (a backslash, a tab, a line break, a dot segment)
is refused outright; the page resolves the address once more before it shows a button
(``source-page.js``).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urlsplit

import scitex_logging as slogging

__all__ = ["FIELD", "LABEL_LENGTH", "read_source_page", "source_pages"]

logger = slogging.getLogger(__name__)

FIELD = "source_page"
#: Longest label shown; a longer one is cut.
LABEL_LENGTH = 40
_MAX_URL = 2000
_PREFIX = "/apps/"
#: What a browser drops or rewrites (spaces, control characters, backslashes), and every
#: letter outside ASCII, among them the look-alikes of the slash. An address has them encoded.
_REWRITTEN = re.compile(r"[^\x21-\x7e]|\\")
#: Encoded in the path: a slash, a backslash or a control character, which the site would decode.
_DECODED = re.compile(r"%(?:2f|5c|[01][0-9a-f]|7f)", re.IGNORECASE)
_DOTS = {".", ".."}
_APP = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")
#: Control characters and those that turn the direction of the text around them.
_UNSEEN = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]+"
)
#: Ticks and crosses, plain, boxed, circled or as emoji: the label stands beside our own
#: verdicts and must not look like one.
_VERDICT_MARKS = re.compile(
    r"[\u2610-\u2612\u2705\u2713-\u2718\u274c\u274e\u2714\ufe0f\u221a\u237b\u2b55\U0001f5f8-\U0001f5f9\U0001f7e2\U0001f534]+"
)


def _app_of(url: object) -> str | None:
    """The app whose page *url* is, or ``None`` when it is no page below ``/apps/``."""
    if not isinstance(url, str) or len(url) > _MAX_URL or _REWRITTEN.search(url):
        return None
    if not url.startswith(_PREFIX):  # so: no scheme, no host, no user, no port
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme or parts.netloc:
        return None
    segments = parts.path.split("/")
    if _DECODED.search(parts.path) or any(re.sub("%2e", ".", segment, flags=re.IGNORECASE) in _DOTS for segment in segments):
        return None
    return segments[2] if _APP.fullmatch(segments[2]) else None


def _plain(label: str) -> str:
    """*label* as one line of text, without marks that look like a verdict."""
    return " ".join(_VERDICT_MARKS.sub(" ", _UNSEEN.sub(" ", label)).split())


def read_source_page(value: object) -> dict[str, str] | None:
    """``{"url", "app", "label"?}`` of a claim's ``source_page``, or ``None`` if it is not usable."""
    if not isinstance(value, Mapping):
        return None
    url = value.get("url")
    app = _app_of(url)
    if app is None:
        return None
    page = {"url": url, "app": app}
    label = value.get("label")
    if isinstance(label, str) and (label := _plain(label)):
        page["label"] = label if len(label) <= LABEL_LENGTH else label[: LABEL_LENGTH - 1].rstrip() + "…"
    return page


def source_pages(request) -> Callable[[Any], Mapping[str, Any]]:
    """Per-claim ``{"source_page": {...}}``, or ``{}``.

    Only behind a host site, which is known by its file links
    (``request.live_paper_evidence_links``): a reader served alone, an export or an
    offline copy has no ``/apps/`` to lead to. A value that is not usable drops the
    field with one line in the log, never the claim.
    """
    hosted = getattr(request, "live_paper_evidence_links", None) is not None

    def for_claim(claim) -> Mapping[str, Any]:
        if not hosted or FIELD not in claim.extras:
            return {}
        page = read_source_page(claim.extras[FIELD])
        if page is None:
            logger.warning("claim %s: source_page is no page below /apps/ on this site; left out", claim.claim_id)
            return {}
        return {FIELD: page}

    return for_claim


# EOF
