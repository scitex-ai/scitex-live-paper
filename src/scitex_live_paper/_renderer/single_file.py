"""Pack one rendered page, and everything it loads, into a single HTML file.

WHY. A rendered site is a folder of pages plus ``assets/``. Opened from disk
(file://) a browser refuses the module scripts and the data fetches of the
viewer, claims and graph pages, and a folder is awkward to mail or archive.
The annotated manuscript page (``paper.html``) needs no fetch at all: its
claims travel inside the page as JSON and its scripts only touch the DOM. So
it can become ONE file a reader double-clicks, offline, with no server and
no Python.

:func:`pack_page` reads a rendered page and writes a copy in which

* every local stylesheet is inlined (``url()`` references in it become
  ``data:`` URIs);
* every local script is inlined, keeping its type (an inline module script
  runs on file:// because nothing is fetched);
* every local ``<img>`` becomes a ``data:`` URI;
* a link to a per-claim graph page becomes the in-page claim anchor
  (``#claim-<id>``), which the page's panel already shows; a link to any
  other local page that is not packed loses its ``href`` (the text stays),
  so nothing in the file points at a file that is not there.

Remote URLs are left alone; the result lists any reference it could not
resolve instead of guessing.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

__all__ = ["PackedPage", "pack_page"]

_STYLESHEET = re.compile(r'<link\s+rel="stylesheet"\s+href="(?P<href>[^"]+)"\s*/?>')
_SCRIPT = re.compile(
    r'<script(?P<before>[^>]*?)\s+src="(?P<src>[^"]+)"(?P<after>[^>]*)>\s*</script>'
)
_IMG = re.compile(r'(?P<head><img\b[^>]*?\ssrc=")(?P<src>[^"]+)(?P<tail>")')
_PAGE_HREF = re.compile(r'\shref="(?P<page>[^"#:?]+\.html)(?P<frag>#[^"]*)?"')
_CSS_URL = re.compile(r"url\(\s*(?P<q>['\"]?)(?P<ref>[^'\")]+)(?P=q)\s*\)")
_CLAIMS_DATA = re.compile(
    r'(?P<open><script id="lp-claims-data" type="application/json">)'
    r"(?P<body>.*?)(?P<close></script>)",
    re.DOTALL,
)
_DEFER = re.compile(r"\s+defer(?:=\"[^\"]*\")?(?=\s|$)")


@dataclass(frozen=True)
class PackedPage:
    """What :func:`pack_page` wrote."""

    path: Path
    bytes: int
    inlined: tuple[str, ...]
    #: local page links that pointed outside the packed file (href removed)
    unlinked: tuple[str, ...] = ()
    #: local references that could not be read (left unchanged)
    missing: tuple[str, ...] = field(default_factory=tuple)


def _is_local(ref: str) -> bool:
    return not (
        ref.startswith(("data:", "//", "#", "/"))
        or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", ref) is not None
    )


def _data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def _html_safe_json(value: Any) -> str:
    """JSON that cannot close its ``<script>`` (same escapes as Jinja ``tojson``)."""
    text = json.dumps(value, ensure_ascii=False)
    for raw, esc in (
        ("<", "\\u003c"),
        (">", "\\u003e"),
        ("&", "\\u0026"),
        ("'", "\\u0027"),
    ):
        text = text.replace(raw, esc)
    return text


def _graph_links(node: Any, found: dict[str, str]) -> None:
    """Collect ``graph_url -> claim_id`` and drop ``graph_url`` in place."""
    if isinstance(node, dict):
        url, cid = node.get("graph_url"), node.get("claim_id")
        if isinstance(url, str) and isinstance(cid, str):
            found[url] = cid
            node["graph_url"] = None
        for value in node.values():
            _graph_links(value, found)
    elif isinstance(node, list):
        for value in node:
            _graph_links(value, found)


def pack_page(page: str | Path, out: str | Path) -> PackedPage:
    """Write *page* and everything it loads into the single file *out*."""
    page = Path(page).expanduser().resolve()
    out = Path(out).expanduser().resolve()
    base = page.parent
    html = page.read_text(encoding="utf-8")
    inlined: list[str] = []
    missing: list[str] = []

    def local_file(ref: str, relative_to: Path) -> Path | None:
        path = (relative_to / ref.split("#", 1)[0].split("?", 1)[0]).resolve()
        if path.is_file():
            return path
        missing.append(ref)
        return None

    def css(match: re.Match[str]) -> str:
        href = match.group("href")
        path = local_file(href, base) if _is_local(href) else None
        if path is None:
            return match.group(0)
        inlined.append(href)

        def url(m: re.Match[str]) -> str:
            ref = m.group("ref")
            asset = local_file(ref, path.parent) if _is_local(ref) else None
            return f'url("{_data_uri(asset)}")' if asset else m.group(0)

        body = _CSS_URL.sub(url, path.read_text(encoding="utf-8"))
        return "<style>\n" + body.replace("</style", "<\\/style") + "\n</style>"

    def script(match: re.Match[str]) -> str:
        src = match.group("src")
        path = local_file(src, base) if _is_local(src) else None
        if path is None:
            return match.group(0)
        inlined.append(src)
        attrs = _DEFER.sub("", match.group("before") + match.group("after"))
        body = path.read_text(encoding="utf-8").replace("</script", "<\\/script")
        return f"<script{attrs}>\n{body}\n</script>"

    def image(match: re.Match[str]) -> str:
        src = match.group("src")
        path = local_file(src, base) if _is_local(src) else None
        if path is None:
            return match.group(0)
        inlined.append(src)
        return match.group("head") + _data_uri(path) + match.group("tail")

    graphs: dict[str, str] = {}

    def claims_data(match: re.Match[str]) -> str:
        data = json.loads(match.group("body"))
        _graph_links(data, graphs)
        return match.group("open") + _html_safe_json(data) + match.group("close")

    html = _CLAIMS_DATA.sub(claims_data, html, count=1)
    html = _STYLESHEET.sub(css, html)
    html = _SCRIPT.sub(script, html)
    html = _IMG.sub(image, html)

    unlinked: list[str] = []

    def page_link(match: re.Match[str]) -> str:
        target = match.group("page")
        if target in graphs:
            return f' href="#claim-{quote(graphs[target], safe="")}"'
        unlinked.append(target + (match.group("frag") or ""))
        return ""

    html = _PAGE_HREF.sub(page_link, html)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return PackedPage(
        path=out,
        bytes=out.stat().st_size,
        inlined=tuple(dict.fromkeys(inlined)),
        unlinked=tuple(dict.fromkeys(unlinked)),
        missing=tuple(dict.fromkeys(missing)),
    )


# EOF
