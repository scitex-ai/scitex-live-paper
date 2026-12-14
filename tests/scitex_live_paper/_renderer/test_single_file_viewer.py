"""``pack_viewer``: the PDF viewer page as ONE html file (opt-in).

WHY THIS FILE EXISTS. Opened from disk (file://) the viewer page is blank:
the browser refuses its module scripts, the dynamic import of PDF.js, the
worker and the JSON fetches. ``pack_viewer`` writes one file that carries
all of them. These tests pin, on the real viewer page rendered from the
``bundle-min`` fixture (no mocks):

* every file the viewer loads at run time (PDF, claims, PDF.js, worker) is
  embedded byte-for-byte as a base64 block with a MIME type a blob needs;
* PDF.js is found relative to the viewer module (``./pdfjs/...`` from
  ``assets/viewer.js``), not relative to the page;
* the blob loader is inlined right after the host, before the viewer module;
* no local file is referenced any more and the file:// notice is dropped;
* a page that is not the viewer is refused;
* ``render --single-file-viewer`` writes the file, and only when asked.
"""

from __future__ import annotations

import base64
import re
from pathlib import Path

import pytest
from click.testing import CliRunner
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._cli.render import render_cmd
from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
BUNDLE_MIN = FIXTURES / "bundle-min"
_BLOCK = re.compile(
    r'<script type="application/octet-stream" data-lp-embed="(?P<key>\w+)"'
    r' data-lp-mime="(?P<mime>[^"]+)">(?P<b64>[A-Za-z0-9+/=]*)</script>'
)


@pytest.fixture
def site(tmp_path: Path) -> Path:
    render_viewer(bundle_module.load(BUNDLE_MIN), tmp_path / "site")
    return tmp_path / "site"


@pytest.fixture
def packed(site: Path, tmp_path: Path):
    result = pack_viewer(site / "viewer.html", tmp_path / "out" / "viewer.html")
    html = result.path.read_text(encoding="utf-8")
    blocks = {
        m["key"]: (m["mime"], base64.b64decode(m["b64"])) for m in _BLOCK.finditer(html)
    }
    return result, html, blocks


class TestEmbeds:
    def test_every_runtime_file_is_embedded_with_its_mime(self, packed):
        # Arrange
        _result, _html, blocks = packed
        # Act
        mimes = {key: mime for key, (mime, _data) in blocks.items()}
        # Assert
        assert mimes == {
            "pdfUrl": "application/pdf",
            "claimsUrl": "application/json",
            "pdfjsUrl": "text/javascript",
            "pdfjsWorkerUrl": "text/javascript",
        }

    def test_the_pdf_is_embedded_byte_for_byte(self, packed, site):
        # Arrange
        _result, _html, blocks = packed
        # Act
        data = blocks["pdfUrl"][1]
        # Assert
        assert data == (site / "manuscript.pdf").read_bytes()

    def test_pdfjs_resolves_relative_to_the_viewer_module(self, packed, site):
        # Arrange
        _result, _html, blocks = packed
        # Act
        data = blocks["pdfjsUrl"][1]
        # Assert
        assert data == (site / "assets" / "pdfjs" / "pdf.min.mjs").read_bytes()

    def test_loader_runs_after_the_host_and_before_the_viewer_module(self, packed):
        # Arrange
        _result, html, _blocks = packed
        # Act
        order = [
            html.index('id="live-paper-pdf-host"'),
            html.index("data-lp-embed"),
            html.index("URL.createObjectURL"),
            html.index("function bootstrap()"),
        ]
        # Assert
        assert order == sorted(order)


class TestSelfContained:
    def test_no_local_file_is_referenced(self, packed):
        # Arrange
        result, html, _blocks = packed
        # Act
        local = re.findall(r'(?:src|href)="(?:assets/|manuscript|claims)[^"]*"', html)
        # Assert
        assert (local, result.missing) == ([], ())

    def test_the_file_url_notice_is_dropped(self, packed):
        # Arrange
        _result, html, _blocks = packed
        # Act
        found = "lp-file-url-notice" in html
        # Assert
        assert found is False

    def test_a_page_that_is_not_the_viewer_is_refused(self, tmp_path: Path):
        # Arrange
        page = tmp_path / "other.html"
        page.write_text("<!doctype html><p>no viewer here</p>", encoding="utf-8")
        # Act
        try:
            pack_viewer(page, tmp_path / "out.html")
            refused = ""
        except ValueError as exc:
            refused = str(exc)
        # Assert
        assert "not a viewer page" in refused


class TestCli:
    def test_single_file_viewer_flag_writes_the_file(self, tmp_path: Path):
        # Arrange
        target = tmp_path / "one" / "viewer.html"
        # Act
        result = CliRunner().invoke(
            render_cmd,
            [
                str(BUNDLE_MIN),
                "--out",
                str(tmp_path / "site"),
                "--single-file-viewer",
                str(target),
            ],
        )
        # Assert
        assert (result.exit_code, target.is_file()) == (0, True), result.output

    def test_without_the_flag_no_single_file_is_written(self, tmp_path: Path):
        # Arrange
        out = tmp_path / "site"
        # Act
        result = CliRunner().invoke(render_cmd, [str(BUNDLE_MIN), "--out", str(out)])
        # Assert
        assert (result.exit_code, "viewer1" in result.output) == (0, False), (
            result.output
        )


# EOF
