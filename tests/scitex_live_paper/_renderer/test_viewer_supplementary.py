"""The static viewer and its one-file export carry the supplement.

``render_viewer`` copies ``supplementary.pdf`` and writes the supplement's
own ``{claim_id: anchor}`` map beside the manuscript's, named on the PDF
host; ``pack_viewer`` embeds every file the host names, so the one file
holds both PDFs. A bundle without a supplement renders as before.
"""

from __future__ import annotations

import json
import re

from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.single_file import pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

from .._two_pdf_bundle import write_two_pdf_bundle

_HOST = re.compile(r'<div id="live-paper-pdf-host"[^>]*>')


def _render(tmp_path, supplement=True):
    root = write_two_pdf_bundle(tmp_path / "bundle", supplement=supplement)
    render_viewer(bundle_module.load(root), tmp_path / "site")
    return tmp_path / "site"


def test_the_viewer_carries_the_supplement_and_its_own_anchors(tmp_path):
    # Arrange
    site = _render(tmp_path)
    # Act
    host = _HOST.search((site / "viewer.html").read_text()).group(0)
    anchors = json.loads((site / "supplementary-anchors.json").read_text())
    # Assert
    assert (
        'data-supplementary-pdf-url="supplementary.pdf"' in host,
        'data-supplementary-anchors-url="supplementary-anchors.json"' in host,
        sorted(anchors),
        (site / "supplementary.pdf").read_bytes()
        == (tmp_path / "bundle" / "supplementary.pdf").read_bytes(),
    ) == (True, True, ["both", "supp_only"], True)


def test_a_viewer_without_a_supplement_names_none(tmp_path):
    # Arrange
    site = _render(tmp_path, supplement=False)
    # Act
    host = _HOST.search((site / "viewer.html").read_text()).group(0)
    # Assert
    assert ("supplementary" in host, (site / "supplementary.pdf").exists()) == (
        False,
        False,
    )


def test_the_one_file_export_embeds_both_pdfs(tmp_path):
    # Arrange
    site = _render(tmp_path)
    # Act
    packed = pack_viewer(site / "viewer.html", tmp_path / "one.html")
    html = packed.path.read_text()
    # Assert
    embedded = set(re.findall(r'data-lp-embed="([A-Za-z]+)"', html))
    assert (
        {"pdfUrl", "supplementaryPdfUrl", "anchorsUrl", "supplementaryAnchorsUrl"}
        <= embedded,
        packed.missing,
    ) == (True, ())
