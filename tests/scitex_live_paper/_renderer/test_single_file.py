"""``pack_page``: one rendered page and everything it loads, as one html file.

WHY THIS FILE EXISTS. A rendered site is a folder; opened from disk its
module scripts and data fetches are refused, and a folder is awkward to mail.
``pack_page`` turns the annotated manuscript page into ONE file. These tests
pin, on a small real page in a temp dir (no mocks):

* local stylesheets, scripts (classic and module) and images are inlined, and
  a stylesheet's ``url()`` becomes a ``data:`` URI;
* a link to a per-claim graph page becomes the in-page ``#claim-<id>`` anchor
  and the embedded claim data no longer names the graph page;
* a link to another local page that is not packed loses its ``href``;
* remote URLs are left alone, and an unreadable reference is reported.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from scitex_live_paper._renderer.single_file import pack_page

_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>'
_CLAIMS = {"claims": [{"claim_id": "auc mean", "graph_url": "claim-graph-auc.html"}]}


@pytest.fixture
def site(tmp_path: Path) -> Path:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "icon.svg").write_text(_SVG, encoding="utf-8")
    (assets / "page.css").write_text(
        "body { background: url('icon.svg'); }\n", encoding="utf-8"
    )
    (assets / "page.js").write_text(
        "window.packed = '</script>' + 1;\n", encoding="utf-8"
    )
    (assets / "header.js").write_text("export const header = 1;\n", encoding="utf-8")
    page = tmp_path / "paper.html"
    page.write_text(
        "<!doctype html><html><head>\n"
        '<link rel="stylesheet" href="assets/page.css">\n'
        '<link rel="stylesheet" href="assets/gone.css">\n'
        '<link rel="stylesheet" href="https://example.org/remote.css">\n'
        "</head><body>\n"
        '<mark data-claim-id="auc mean"><a href="claim-graph-auc.html">0.88</a></mark>\n'
        '<a href="claims.html#needs-inspection">Needs inspection</a>\n'
        '<a href="#claim-auc">in page</a>\n'
        '<img alt="fig" src="assets/icon.svg">\n'
        '<script type="module" src="assets/header.js"></script>\n'
        '<script id="lp-claims-data" type="application/json">'
        f"{json.dumps(_CLAIMS)}</script>\n"
        '<script src="assets/page.js" defer></script>\n'
        "</body></html>\n",
        encoding="utf-8",
    )
    return page


@pytest.fixture
def packed(site: Path, tmp_path: Path):
    result = pack_page(site, tmp_path / "out" / "single.html")
    return result, result.path.read_text(encoding="utf-8")


class TestInlining:
    def test_no_local_asset_is_referenced(self, packed):
        # Arrange
        _result, html = packed
        # Act
        local = re.findall(r'(?:src|href)="assets/(?!gone)[^"]*"', html)
        # Assert
        assert local == []

    def test_stylesheet_url_becomes_a_data_uri(self, packed):
        # Arrange
        _result, html = packed
        # Act
        style = html.split("<style>", 1)[1].split("</style>", 1)[0]
        # Assert
        assert 'url("data:image/svg+xml;base64,' in style

    def test_module_script_keeps_its_type(self, packed):
        # Arrange
        _result, html = packed
        # Act
        found = '<script type="module">\nexport const header = 1;' in html
        # Assert
        assert found

    def test_classic_script_is_inlined_without_defer_and_cannot_close_early(
        self, packed
    ):
        # Arrange
        _result, html = packed
        # Act
        found = "<script>\nwindow.packed = '<\\/script>' + 1;" in html
        # Assert
        assert found

    def test_image_becomes_a_data_uri(self, packed):
        # Arrange
        _result, html = packed
        # Act
        found = '<img alt="fig" src="data:image/svg+xml;base64,' in html
        # Assert
        assert found


class TestLinks:
    def test_graph_page_link_becomes_the_claim_anchor(self, packed):
        # Arrange
        _result, html = packed
        # Act
        found = '<a href="#claim-auc%20mean">0.88</a>' in html
        # Assert
        assert found

    def test_embedded_claim_data_no_longer_names_the_graph_page(self, packed):
        # Arrange
        _result, html = packed
        # Act
        body = html.split('type="application/json">', 1)[1].split("</script>", 1)[0]
        # Assert
        assert json.loads(body)["claims"][0]["graph_url"] is None

    def test_other_local_page_link_loses_its_href(self, packed):
        # Arrange
        result, html = packed
        # Act
        kept_text = "<a>Needs inspection</a>" in html
        # Assert
        assert (kept_text, result.unlinked) == (True, ("claims.html#needs-inspection",))

    def test_in_page_and_remote_references_are_left_alone(self, packed):
        # Arrange
        _result, html = packed
        # Act
        kept = (
            '<a href="#claim-auc">in page</a>' in html,
            'href="https://example.org/remote.css"' in html,
        )
        # Assert
        assert kept == (True, True)

    def test_an_unreadable_reference_is_reported_and_left(self, packed):
        # Arrange
        result, html = packed
        # Act
        kept = 'href="assets/gone.css"' in html
        # Assert
        assert (kept, result.missing) == (True, ("assets/gone.css",))


# EOF
