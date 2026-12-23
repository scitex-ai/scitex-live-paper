"""The static claims page prints what a claim says as text, never as markup.

A claim's words come from a manuscript and its evidence files, which other people
write. No mocks: a real bundle and the real renderer.
"""

import json
import shutil
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._renderer.claims import render_claims_sidebar

BUNDLE_MIN = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
MARKUP = "<img src=x onerror=alert(1)>"


def _page(tmp_path: Path, **changes) -> str:
    """The claims page of a bundle whose first claim has *changes*."""
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    claims = json.loads((bundle / "claims.json").read_text())
    claims["claims"][0].update(changes)
    (bundle / "claims.json").write_text(json.dumps(claims))
    out = render_claims_sidebar(bundle_module.load(bundle), tmp_path / "site")
    return out.claims_html.read_text(encoding="utf-8")


@pytest.mark.parametrize("field", ["claim_value", "source_file", "source_session"])
def test_markup_in_a_claim_stays_text(tmp_path, field):
    # Arrange
    changes = {field: MARKUP}
    # Act
    page = _page(tmp_path, **changes)
    # Assert
    assert (MARKUP in page, "&lt;img src=x onerror=alert(1)&gt;" in page) == (False, True)


def test_a_less_than_sign_in_a_claim_is_shown_as_written(tmp_path):
    # Arrange
    value = "Fig 1 shows p<0.05"
    # Act
    page = _page(tmp_path, claim_value=value)
    # Assert
    assert "p&lt;0.05" in page and "p<0.05" not in page
