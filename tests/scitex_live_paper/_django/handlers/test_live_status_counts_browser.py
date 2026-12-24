"""The counts, the tabs, the badges and the PDF marks take the one present state, in Chromium (no mocks).

What the paper was made with (a stored state) and what the check finds meet in
the server's one answer; here the reader shows it.
"""

from __future__ import annotations

import json

import pytest

from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_live_status_browser import live_host, write_report  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

SEEN = """() => {
  const shown = (e) => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
  return {
    counts: Object.fromEntries([...document.querySelectorAll('.lp-claim-summary-state')]
      .filter((c) => c.dataset.count !== '0').map((c) => [c.dataset.group, Number(c.dataset.count)])),
    tab: document.querySelector('.lp-claim-type-tabs [data-claim-type="all"]').textContent,
    line: document.querySelector('#live-paper-live-checked').textContent,
    badges: Object.fromEntries([...document.querySelectorAll('.lp-claim[data-claim-id]')].map((row) => [row.dataset.claimId,
      [...row.querySelectorAll(':scope > .lp-claim-status, :scope > .lp-claim-present')].filter(shown).length])),
    marks: Object.fromEntries([...document.querySelectorAll('.lp-rich-overlay')]
      .map((mark) => [mark.dataset.overlayId, mark.dataset.status])),
    edges: Object.fromEntries([...document.querySelectorAll('.lp-claim[data-claim-id]')]
      .map((row) => [row.dataset.claimId, getComputedStyle(row).borderLeftColor])),
  };
}"""
LEVEL_1 = {"verification": {"verdict": "verified", "achieved_level": 1}}
LEVEL_2 = {"verification": {"verdict": "verified", "achieved_level": 2}}


@pytest.mark.parametrize(("stored", "found", "counts", "marks"), [
    # verified when the paper was made, and the files hold
    (("verified", "verified"), (LEVEL_2, LEVEL_1), {"verified": 2}, ("verified", "verified")),
    # never checked before: the check compares the first, of the second it knows the file only
    (("registered", "registered"), (LEVEL_2, LEVEL_1), {"verified": 1, "suspect": 1}, ("verified", "registered")),
    # a failure found when the paper was made is not undone
    (("verified", "mismatch"), (LEVEL_2, LEVEL_2), {"verified": 1, "failed": 1}, ("verified", "mismatch")),
])
def test_every_place_counts_the_same_states(live_host, mounted_browser, stored, found, counts, marks):  # noqa: F811
    # Arrange
    project, bundle, _ = live_host
    record = json.loads((bundle / "claims.json").read_text())
    for n, (claim, status) in enumerate(zip(record["claims"], stored, strict=True)):
        claim.update(status=status, anchor={"page": 1, "bbox": [72, 600 - 40 * n, 200, 615 - 40 * n]})
    (bundle / "claims.json").write_text(json.dumps(record))
    write_report(project, bundle, F01=found[0], F02=found[1])
    # Act
    with _reader(mounted_browser, 1_440, 900) as page:
        page.wait_for_selector('.lp-rich-overlay[data-overlay-id="F02"]', state="attached")
        page.locator("#lp-all-claims-tab").click()
        page.wait_for_selector("#live-paper-live-checked")
        page.wait_for_selector('.lp-claim[data-claim-id="F01"][data-present-group="verified"]')
        _shot(page, f"live-counts-{'-'.join(stored)}")
        seen = page.evaluate(SEEN)
    # Assert: one badge a row, and the tab counts what the states count.
    assert (seen["counts"], seen["badges"], seen["marks"], f"({counts['verified']}/2)" in seen["tab"],
            seen["edges"]["F01"] == seen["edges"]["F02"]) == (
        counts, {"F01": 1, "F02": 1}, dict(zip(("F01", "F02"), marks, strict=True)), True, counts == {"verified": 2}), seen
