"""How a value's mark looks on the page, in Chromium (no mocks).

A real mounted Django server and the real reader over a real PDF whose anchors
place one value. A passed value is a light tint and nothing else, so the text
reads as printed; a value that needs a look also has an underline.
"""

from __future__ import annotations

import hashlib
import json
import shutil

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import TWELVE_PAGES, _reader, _shot

VALUE_BOX = [150, 590, 200, 604]

#: The mark's underline (the blur-free inset shadow's offset, px) and its tint's opacity.
MARK = """() => {
  const style = getComputedStyle(document.querySelector('.lp-rich-overlay[data-overlay-id="val:one"]'));
  const offsets = style.boxShadow.replace(/(rgba?|color)\([^)]*\)/g, '').match(/-?[\d.]+px/g) || ['0', '0'];
  const alpha = style.backgroundColor.match(/[/,]\s*([\d.]+)\)$/);
  return { underline: Math.abs(parseFloat(offsets[1])), tint: alpha ? parseFloat(alpha[1]) : 1 };
}"""


def _value_paper(host, status):
    root = host.roots["alice"]
    shutil.copyfile(TWELVE_PAGES, root / "manuscript.pdf")
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"] = [
        dict(claims["claims"][0], claim_id="val:one", claim_type="value", status=status)
    ]
    registry.write_text(json.dumps(claims))
    anchors = {"val:one": {"page": 1, "bbox": VALUE_BOX, "kind": "value"}}
    pdf_sha256 = hashlib.sha256(TWELVE_PAGES.read_bytes()).hexdigest()
    (root / "pdf-anchors.json").write_text(
        json.dumps({"pdf_sha256": pdf_sha256, "anchors": anchors})
    )


def _mark(host, browser, status):
    _value_paper(host, status)
    with _reader(browser, 1280, 900) as page:
        page.wait_for_selector('.lp-rich-overlay[data-overlay-id="val:one"]')
        _shot(page, f"value-mark-{status}")
        return page.evaluate(MARK)


@pytest.mark.parametrize(("status", "underline"), [("verified", 0), ("suspect", 2), ("mismatch", 2)])
def test_only_a_state_that_needs_a_look_is_underlined(evidence_host, mounted_browser, status, underline):  # noqa: F811
    # Arrange
    host = evidence_host
    # Act
    mark = _mark(host, mounted_browser, status)
    # Assert
    assert mark["underline"] == underline


def test_passed_value_is_a_light_tint(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    host = evidence_host
    # Act
    mark = _mark(host, mounted_browser, "verified")
    # Assert
    assert 0.1 <= mark["tint"] <= 0.3
