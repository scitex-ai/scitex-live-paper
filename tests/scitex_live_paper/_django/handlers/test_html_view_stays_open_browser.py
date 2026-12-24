"""Who reads the HTML manuscript stays in it, in Chromium (no mocks).

A number is clicked there, then a file in the evidence pane: the paper does not
go back to the PDF, and the number stays marked and in sight. The file's name
is written like the words around it, also where a host sets its own code font.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader

DESKTOP = {"width": 1_440, "height": 900}

#: The marked number: is it in sight, in the open HTML manuscript?
SEEN = """() => {
  const frame = document.querySelector('#lp-format-panel-html iframe');
  const mark = frame.contentDocument.querySelector('mark.lp-claim-span[data-lp-active]');
  const box = mark?.getBoundingClientRect();
  return {
    view: document.querySelector('#live-paper-root').dataset.manuscriptFormat,
    marked: mark?.dataset.claimId ?? null,
    inSight: Boolean(box) && box.top >= 0 && box.bottom <= frame.contentWindow.innerHeight,
  };
}"""

STAYS = {"view": "html", "marked": "value", "inSight": True}


@pytest.fixture(name="html_page")
def _html_page(evidence_host, mounted_browser):  # noqa: F811
    root = evidence_host.roots["alice"]
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"] = [dict(claims["claims"][0], claim_id="value", claim_type="value")]
    registry.write_text(json.dumps(claims))
    # Printed in the PDF, too: that is where the paper used to jump.
    pdf = hashlib.sha256((root / "manuscript.pdf").read_bytes()).hexdigest()
    anchors = {"value": {"page": 1, "bbox": [72, 100, 120, 112]}}
    (root / "pdf-anchors.json").write_text(json.dumps({"pdf_sha256": pdf, "anchors": anchors}))
    paper = root / "paper.tex"
    filler = "\n\n".join(f"Paragraph {n} of the text." for n in range(80))
    paper.write_text(paper.read_text() + "\n\n" + filler + "\n")
    with _reader(mounted_browser, **DESKTOP) as page:
        page.locator("#lp-format-html").click()
        frame = page.frame_locator("#lp-format-panel-html iframe")
        frame.locator("html[data-lp-paper-ready]").wait_for(state="attached")
        frame.locator("mark#claim-value a").click()
        page.locator(
            ".lp-claim-detail[data-claim-id=value] .lp-graph-node"
        ).first.wait_for(state="attached")
        yield page


def test_a_file_of_the_chain_keeps_the_html_view(html_page):
    # Arrange
    button = html_page.locator(
        ".lp-claim-detail button.lp-chain-row, .lp-claim-detail .lp-chain-row button"
    ).first
    # Act
    button.click()
    html_page.wait_for_timeout(500)
    # Assert
    assert html_page.evaluate(SEEN) == STAYS


def test_the_list_of_claims_shows_the_number_in_the_html_view(html_page):
    # Arrange: the text has been scrolled away from the number.
    html_page.evaluate(
        "() => { const view = document.querySelector('#lp-format-panel-html iframe').contentWindow;"
        " view.scrollTo(0, view.document.body.scrollHeight); }"
    )
    # Act
    html_page.evaluate(
        "() => document.querySelector('#live-paper-root').dispatchEvent("
        "new CustomEvent('live-paper:claim', { detail: { id: 'value', navigate: true } }))"
    )
    html_page.wait_for_timeout(500)
    # Assert
    assert html_page.evaluate(SEEN) == STAYS


def test_a_file_name_is_written_like_the_words_around_it(html_page):
    # Arrange: the host's rule for code (a typewriter face at the end of its list).
    html_page.add_style_tag(content='code, pre { font-family: "Courier New", monospace; }')
    html_page.locator(".lp-claim-detail .lp-chain-row").last.click()
    html_page.locator(".lp-source-preview code").first.wait_for(state="attached")
    # Act
    fonts = html_page.evaluate("""() => {
      const font = (node) => getComputedStyle(node).fontFamily;
      const names = [...document.querySelectorAll('.lp-claim-source code, .lp-source-preview > code')];
      return [names.length > 0, names.every((node) => font(node) === font(node.parentElement))];
    }""")
    # Assert
    assert fonts == [True, True]


# EOF
