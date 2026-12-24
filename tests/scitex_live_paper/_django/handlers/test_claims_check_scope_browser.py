"""The pane says how far a passed check reaches: up to the value (no mocks).

A real mounted Django server and the real reader: the supported claim "later"
says so in the reader's language; the claim "value", which did not pass, and a
claim marked as the author's interpretation do not.
"""

from __future__ import annotations

import json

import pytest

from .test_claims_evidence_panel_browser import _prepare
from .test_evidence_pages import evidence_host, with_files  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

EN = "Checked up to this value. What the sentence concludes is up to the authors."
SENTENCE = "The evidence behind this sentence was checked. What it concludes is up to the authors."
JA = "確認したのは、この数値までです。文の解釈は著者によるものです。"


def _scope(browser, claim_id, lang="en", name=None):
    """The scope lines in the pane of *claim_id*, opened in language *lang*."""
    with _reader(browser, 1_440, 900) as page:
        page.locator("#live-paper-claims").wait_for()
        page.evaluate(
            "lang => { document.getElementById('live-paper-root').lang = lang; }", lang
        )
        page.evaluate("id => { location.hash = 'claim-' + id; }", claim_id)
        pane = page.locator(f".lp-claim-detail[data-claim-id='{claim_id}']")
        pane.locator(".lp-evidence-state").wait_for()
        if name:
            pane.scroll_into_view_if_needed()
            _shot(page, name)
        return pane.locator(".lp-check-scope").all_inner_texts()


@pytest.mark.parametrize(("lang", "expected"), [("en", EN), ("ja", JA)])
def test_a_supported_claim_says_how_far_the_check_reaches(
    evidence_host, mounted_browser, lang, expected
):
    # Arrange
    _prepare(evidence_host)
    with_files(evidence_host)
    # Act
    lines = _scope(mounted_browser, "later", lang, f"check-scope-{lang}")
    # Assert
    assert lines == [expected]


def test_a_sentence_says_that_only_its_evidence_was_checked(
    evidence_host, mounted_browser
):
    # Arrange: scitex-clew exports a sentence claim as claim_type "text"
    _prepare(evidence_host)
    with_files(evidence_host)
    path = evidence_host.roots["alice"] / "claims.json"
    data = json.loads(path.read_text())
    next(c for c in data["claims"] if c["claim_id"] == "later")["claim_type"] = "text"
    path.write_text(json.dumps(data))
    # Act
    lines = _scope(mounted_browser, "later")
    # Assert
    assert lines == [SENTENCE]


def test_a_claim_that_did_not_pass_has_no_scope_line(evidence_host, mounted_browser):
    # Arrange
    _prepare(evidence_host)
    with_files(evidence_host)
    # Act
    lines = _scope(mounted_browser, "value")
    # Assert
    assert lines == []


def test_an_author_interpretation_has_no_scope_line(evidence_host, mounted_browser):
    # Arrange
    _prepare(evidence_host)
    with_files(evidence_host)
    report = evidence_host.reports["alice"]["claims"]
    later = next(entry for entry in report if entry["claim_id"] == "later")
    later["evidence_relation"] = "author_interpretation"
    # Act
    lines = _scope(mounted_browser, "later")
    # Assert
    assert lines == []


# EOF
