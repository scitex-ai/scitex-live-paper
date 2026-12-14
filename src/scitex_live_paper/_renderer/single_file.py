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
  so nothing in the file points at a file that is not there;
* the "needs a local web server" notice is dropped (the packed page is
  exactly what works without one).

:func:`pack_viewer` does the same for the PDF viewer page (``viewer.html``)
and also carries the files the viewer loads at run time -- the PDF, the
claims, the anchors map, PDF.js and its worker -- as base64 blocks that a
small classic script turns into ``blob:`` URLs. It is opt-in because the
file is large (the PDF plus about 2 MB).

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

__all__ = ["PackedPage", "pack_page", "pack_viewer"]

_ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_EMBEDS_JS = _ASSETS_DIR / "single-file-embeds.js"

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
# templates/_file_url_notice.html.j2: the notice and its classic script.
_FILE_URL_NOTICE = re.compile(
    r'<div id="lp-file-url-notice"[\s>].*?</div>\s*'
    r'<script src="[^"]*file-url-notice\.js"></script>\n?',
    re.DOTALL,
)
_VIEWER_HOST = re.compile(r'<div id="live-paper-pdf-host"[^>]*>\s*</div>')
_VIEWER_URL = re.compile(r'\sdata-(?P<name>[a-z-]+)-url="(?P<ref>[^"]*)"')
_VIEWER_ENTRY = re.compile(r'<script type="module" src="(?P<src>[^"]*viewer\.js)"')
#: MIME types a blob must carry to be imported / run as a module worker.
_EMBED_MIME = {
    ".mjs": "text/javascript",
    ".js": "text/javascript",
    ".json": "application/json",
    ".pdf": "application/pdf",
}


@dataclass(frozen=True)
class PackedPage:
    """What :func:`pack_page` / :func:`pack_viewer` wrote."""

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


def _script_text(path: Path) -> str:
    """A script file's text, unable to close the ``<script>`` it is put in."""
    return path.read_text(encoding="utf-8").replace("</script", "<\\/script")


class _Inliner:
    """Inline the local stylesheets, scripts and images of one page.

    Records what it inlined and what it could not read, for
    :class:`PackedPage`.
    """

    def __init__(self, base: Path) -> None:
        self.base = base
        self.inlined: list[str] = []
        self.missing: list[str] = []

    def local_file(self, ref: str, relative_to: Path | None = None) -> Path | None:
        where = self.base if relative_to is None else relative_to
        path = (where / ref.split("#", 1)[0].split("?", 1)[0]).resolve()
        if path.is_file():
            return path
        self.missing.append(ref)
        return None

    def _css(self, match: re.Match[str]) -> str:
        href = match.group("href")
        path = self.local_file(href) if _is_local(href) else None
        if path is None:
            return match.group(0)
        self.inlined.append(href)

        def url(m: re.Match[str]) -> str:
            ref = m.group("ref")
            asset = self.local_file(ref, path.parent) if _is_local(ref) else None
            return f'url("{_data_uri(asset)}")' if asset else m.group(0)

        body = _CSS_URL.sub(url, path.read_text(encoding="utf-8"))
        return "<style>\n" + body.replace("</style", "<\\/style") + "\n</style>"

    def _script(self, match: re.Match[str]) -> str:
        src = match.group("src")
        path = self.local_file(src) if _is_local(src) else None
        if path is None:
            return match.group(0)
        self.inlined.append(src)
        attrs = _DEFER.sub("", match.group("before") + match.group("after"))
        return f"<script{attrs}>\n{_script_text(path)}\n</script>"

    def _image(self, match: re.Match[str]) -> str:
        src = match.group("src")
        path = self.local_file(src) if _is_local(src) else None
        if path is None:
            return match.group(0)
        self.inlined.append(src)
        return match.group("head") + _data_uri(path) + match.group("tail")

    def __call__(self, html: str) -> str:
        html = _FILE_URL_NOTICE.sub("", html)
        html = _STYLESHEET.sub(self._css, html)
        html = _SCRIPT.sub(self._script, html)
        return _IMG.sub(self._image, html)

    def write(
        self, out: Path, html: str, unlinked: list[str] | None = None
    ) -> PackedPage:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
        return PackedPage(
            path=out,
            bytes=out.stat().st_size,
            inlined=tuple(dict.fromkeys(self.inlined)),
            unlinked=tuple(dict.fromkeys(unlinked or ())),
            missing=tuple(dict.fromkeys(self.missing)),
        )


def _without_graph_pages(html: str) -> tuple[str, dict[str, str]]:
    """Drop ``graph_url`` from the embedded evidence data (``#lp-claims-data``).

    The per-claim graph pages are not packed, so the panel's "Full graph"
    link would point at a missing file; the panel itself shows the graph.
    Returns the page and ``{graph page: claim id}`` for rewriting links.
    """
    graphs: dict[str, str] = {}

    def claims_data(match: re.Match[str]) -> str:
        data = json.loads(match.group("body"))
        _graph_links(data, graphs)
        return match.group("open") + _html_safe_json(data) + match.group("close")

    return _CLAIMS_DATA.sub(claims_data, html, count=1), graphs


def pack_page(page: str | Path, out: str | Path) -> PackedPage:
    """Write *page* and everything it loads into the single file *out*."""
    page = Path(page).expanduser().resolve()
    out = Path(out).expanduser().resolve()
    html = page.read_text(encoding="utf-8")
    inliner = _Inliner(page.parent)
    html, graphs = _without_graph_pages(html)
    html = inliner(html)

    unlinked: list[str] = []

    def page_link(match: re.Match[str]) -> str:
        target = match.group("page")
        if target in graphs:
            return f' href="#claim-{quote(graphs[target], safe="")}"'
        unlinked.append(target + (match.group("frag") or ""))
        return ""

    html = _PAGE_HREF.sub(page_link, html)
    return inliner.write(out, html, unlinked)


def _dataset_key(name: str) -> str:
    """``pdfjs-worker`` -> ``pdfjsWorkerUrl`` (the ``data-*-url`` dataset key)."""
    words = f"{name}-url".split("-")
    return words[0] + "".join(w.capitalize() for w in words[1:])


def pack_viewer(page: str | Path, out: str | Path) -> PackedPage:
    """Write the PDF viewer page *page* (``viewer.html``) as the ONE file *out*.

    Besides what :func:`pack_page` inlines, every file named by a
    ``data-*-url`` of ``#live-paper-pdf-host`` -- the manuscript PDF,
    ``claims.json``, the anchors map, PDF.js and its worker -- is embedded
    as a base64 block. ``single-file-embeds.js``, inlined after the host as
    a classic script, turns each block into a ``blob:`` URL and writes it
    back into the host before the viewer module runs, so ``viewer.js`` loads
    exactly as over http (``import()``, a module ``Worker``, ``fetch()``)
    and nothing is read from disk on file://.

    Opt-in, because of size: the PDF grows by a third in base64, and PDF.js
    with its worker adds about 2 MB.
    """
    page = Path(page).expanduser().resolve()
    out = Path(out).expanduser().resolve()
    base = page.parent
    html = page.read_text(encoding="utf-8")
    host = _VIEWER_HOST.search(html)
    if host is None:
        raise ValueError(f"{page} is not a viewer page (no #live-paper-pdf-host)")
    inliner = _Inliner(base)
    # viewer.js imports PDF.js relative to ITS OWN url (import() in a
    # module); the other data-*-url values are relative to the page.
    entry = _VIEWER_ENTRY.search(html)
    module_dir = (base / entry.group("src")).parent if entry else base

    blocks: list[str] = []
    for attr in _VIEWER_URL.finditer(host.group(0)):
        name, ref = attr.group("name"), attr.group("ref")
        if not ref or not _is_local(ref):
            continue
        path = inliner.local_file(ref, module_dir if name == "pdfjs" else base)
        if path is None:
            continue
        inliner.inlined.append(ref)
        mime = _EMBED_MIME.get(path.suffix.lower()) or (
            mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        )
        payload = base64.b64encode(path.read_bytes()).decode("ascii")
        blocks.append(
            f'<script type="application/octet-stream" data-lp-embed="{_dataset_key(name)}"'
            f' data-lp-mime="{mime}">{payload}</script>'
        )

    loader = f"<script>\n{_script_text(_EMBEDS_JS)}\n</script>"
    html = html[: host.end()] + "\n" + "\n".join([*blocks, loader]) + html[host.end() :]
    html, _graphs = _without_graph_pages(html)
    return inliner.write(out, inliner(html))


# EOF
