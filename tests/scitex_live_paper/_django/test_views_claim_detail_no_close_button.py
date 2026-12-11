"""The Selected claim pane has no Close button.

Selecting another claim or the All claims tab replaces the pane, so a Close
button is redundant.  The All claims tab is the way back on every viewport.
"""

from __future__ import annotations

from pathlib import Path

import scitex_live_paper

_PKG = Path(scitex_live_paper.__file__).resolve().parent / "_django"
_STATIC = _PKG / "static" / "live_paper"
_TEMPLATE = _PKG / "templates" / "live_paper" / "reader_workspace.html"


def test_claim_detail_close_button_is_gone_from_js_and_css():
    # Arrange
    files = [
        _STATIC / "js" / "claim-details.js",
        _STATIC / "js" / "viewer-entry.js",
        _STATIC / "css" / "viewer.css",
    ]
    # Act
    offenders = [f.name for f in files if "lp-claim-detail-close" in f.read_text()]
    # Assert
    assert offenders == []


def test_all_claims_tab_is_in_the_workspace_template():
    # Arrange
    html = _TEMPLATE.read_text()
    # Act
    present = 'id="lp-all-claims-tab"' in html
    # Assert
    assert present


def test_all_claims_tab_is_not_hidden_by_a_stylesheet_rule():
    # Arrange
    css = (_STATIC / "css" / "viewer.css").read_text()
    # Act
    mentioned = "lp-all-claims-tab" in css
    # Assert
    assert not mentioned
