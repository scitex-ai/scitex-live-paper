"""The counts, the tabs, the rows and the PDF marks follow the live check, in Chromium (no mocks).

A paper keeps the states it was made with. Once a source has changed since, no
place in the reader may go on calling the numbers resting on it verified.
"""

from __future__ import annotations

import json

import pytest

from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_live_status_browser import RECHECK, live_host  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

SEEN = """() => {
  const shown = (e) => !!e && e.getClientRects().length > 0;
  const chips = [...document.querySelectorAll('.lp-claim-summary-state')];
  return {
    counts: Object.fromEntries(chips.map((c) => [c.dataset.group, Number(c.dataset.count)])),
    words: chips.map((c) => c.textContent).join(' '),
    tab: document.querySelector('.lp-claim-type-tabs [data-claim-type="all"]').textContent,
    stored: [...document.querySelectorAll('.lp-claim[data-claim-id]')]
      .filter((row) => shown(row.querySelector(':scope > .lp-claim-status'))).map((row) => row.dataset.claimId),
    marks: Object.fromEntries([...document.querySelectorAll('.lp-rich-overlay')]
      .map((mark) => [mark.dataset.overlayId, mark.dataset.status])),
  };
}"""


@pytest.fixture
def verified_paper(live_host):  # noqa: F811
    """Two numbers, both verified when the paper was made and both printed on page 1."""
    _, bundle, _ = live_host
    claims = json.loads((bundle / "claims.json").read_text())["claims"]
    for n, claim in enumerate(claims):
        claim.update(status="verified", anchor={"page": 1, "bbox": [72, 600 - 40 * n, 200, 615 - 40 * n]})
    (bundle / "claims.json").write_text(json.dumps({"claims": claims}))
    return bundle


def _seen(page, wait_for, shot):
    page.wait_for_selector('.lp-rich-overlay[data-overlay-id="F02"]', state="attached")
    page.get_by_role("tab", name="All claims").or_(page.locator("#lp-all-claims-tab")).first.click()
    page.wait_for_selector(wait_for, state="attached")
    _shot(page, shot)
    return page.evaluate(SEEN)


def test_untouched_sources_leave_every_number_verified(verified_paper, mounted_browser):  # noqa: F811
    # Arrange
    last_row = '.lp-claim[data-claim-id="F02"] .lp-claim-live'
    # Act
    with _reader(mounted_browser, 1_280, 800) as page:
        seen = _seen(page, last_row, "live-counts-intact")
    # Assert
    assert (seen["counts"], "(2/2)" in seen["tab"], seen["stored"], seen["marks"]) == (
        {"verified": 2, "suspect": 0, "failed": 0, "exception": 0}, True, ["F01", "F02"],
        {"F01": "verified", "F02": "verified"}), seen


def test_a_changed_source_leaves_verified_everywhere_at_once(verified_paper, mounted_browser):  # noqa: F811
    # Arrange: the reader is open and shows both as verified.
    with _reader(mounted_browser, 1_280, 800) as page:
        _seen(page, '.lp-claim[data-claim-id="F02"] .lp-claim-live', "live-counts-before")
        page.evaluate("() => { document.documentElement.lang = 'ja'; document.getElementById('live-paper-root').lang = 'ja'; }")
        # Act
        (verified_paper / "sources" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
        page.evaluate(RECHECK)
        page.wait_for_selector('#live-paper-live-status[data-state="broken"]')
        seen = _seen(page, '.lp-claim[data-claim-id="F02"][data-live-status="source_changed"]', "live-counts-changed")
    # Assert
    assert (seen["counts"], "元資料が変わった (1/2)" in seen["words"], "(1/2)" in seen["tab"], seen["stored"], seen["marks"]) == (
        {"verified": 1, "suspect": 0, "failed": 0, "exception": 0, "changed": 1}, True, True, ["F01"],
        {"F01": "verified", "F02": "suspect"}), seen


def test_a_missing_source_counts_as_changed_not_as_a_mismatch(verified_paper, mounted_browser):  # noqa: F811
    # Arrange
    (verified_paper / "sources" / "jobs.csv").unlink()
    # Act
    with _reader(mounted_browser, 1_280, 800) as page:
        seen = _seen(page, '.lp-claim-summary-state[data-group="changed"]', "live-counts-missing")
    # Assert
    assert (seen["counts"]["verified"], seen["counts"]["failed"], seen["counts"]["changed"]) == (1, 0, 1), seen


def test_a_sentence_on_a_changed_number_is_no_longer_verified(verified_paper, mounted_browser):  # noqa: F811
    # Arrange: S1 states the changing number, S2 rests on S1, S3 states the other one.
    path = verified_paper / "claims.json"
    claims = json.loads(path.read_text())["claims"]
    for n, (claim_id, rests) in enumerate((("S1", ["F02"]), ("S2", ["S1", "cite:Smith2020"]), ("S3", ["F01"]))):
        claims.append({"claim_id": claim_id, "file_path": "manuscript.pdf", "claim_type": "text",
                       "claim_value": claim_id, "status": "verified",
                       "supports": rests, "anchor": {"page": 1, "bbox": [72, 400 - 40 * n, 200, 415 - 40 * n]}})
    path.write_text(json.dumps({"claims": claims}))
    (verified_paper / "sources" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
    # Act
    with _reader(mounted_browser, 1_280, 800) as page:
        seen = _seen(page, '.lp-claim[data-claim-id="S2"][data-live-group="suspect"] .lp-claim-rests', "live-counts-sentence")
    # Assert
    assert (seen["counts"], seen["stored"], seen["marks"]["S1"], seen["marks"]["S2"], seen["marks"]["S3"]) == (
        {"verified": 2, "suspect": 2, "failed": 0, "exception": 0, "changed": 1}, ["F01", "S3"],
        "suspect", "suspect", "sentence"), seen
