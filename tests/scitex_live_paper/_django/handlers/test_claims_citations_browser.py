"""Citations are their own kind: a Citations tab, a source view, a totals line.

A real mounted Django server and the real reader at phone width (no mocks).
The bundle's claims.json lists three citation claims apart from its claims
(schema 1.7 ``citations``). The banner reads "N claims · K citations" while the
four states count claims only; the claim-type tabs end with "Citations (v/K)";
the Citations tab lists the citations, and opening one shows its source: the
formatted reference, the DOI link and the entry compared with the resolved
record, field by field.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from wsgiref.simple_server import make_server

import pytest
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader


def _field(entry, source, match):
    return {"entry": entry, "source": source, "match": match}


CITATIONS = [
    {
        "claim_id": "kucsko2013",
        "claim_type": "citation",
        "cite_key": "kucsko2013",
        "status": "verified",
        "checked": True,
        "reason": "The DOI resolves and the record's title, first author and year match the entry.",
        "reference": "Kucsko, G. et al. (2013). Nanometre-scale thermometry in a living cell. Nature.",
        "doi": "10.1038/nature12373",
        "link": "https://doi.org/10.1038/nature12373",
        "bib_file": "00_shared/bib_files/refs.bib",
        "bib_entry_sha256": "ab" * 32,
        "check": {
            "resolver": "crossref-local",
            "checked_at": "2026-12-07T01:02:03+00:00",
            "fields": {
                "title": _field(
                    "Nanometre-scale thermometry in a living cell",
                    "Nanometre-scale thermometry in a living cell",
                    True,
                ),
                "authors": _field("Kucsko, G.", "G. Kucsko", True),
                "year": _field(2013, 2013, True),
            },
        },
    },
    {
        "claim_id": "doe2020",
        "claim_type": "citation",
        "cite_key": "doe2020",
        "status": "suspect",
        "checked": False,
        "reason": "The entry has no DOI, so it could not be looked up.",
        "reference": "Doe, J. (2020). A report without an identifier.",
    },
    {
        "claim_id": "smith2013",
        "claim_type": "citation",
        "cite_key": "smith2013",
        "status": "failed",
        "checked": True,
        "reason": "The DOI resolves, but the record differs from the entry (title, authors)",
        "reference": "Smith, J. (2013). An entirely different title.",
        "doi": "10.1038/nature12373",
        "link": "https://doi.org/10.1038/nature12373",
        "check": {
            "resolver": "crossref-local",
            "fields": {
                "title": _field(
                    "An entirely different title",
                    "Nanometre-scale thermometry in a living cell",
                    False,
                ),
                "authors": _field("Smith, J.", "G. Kucsko", False),
                "year": _field(2013, 2013, True),
            },
        },
    },
]


def _prepare(host):
    registry = host.roots["alice"] / "claims.json"
    payload = json.loads(registry.read_text())
    payload["citations"] = CITATIONS
    payload["citations_count"] = len(CITATIONS)
    payload.setdefault("attestation", {})["citation_counts"] = {
        "text": "3 citations, 2 checked against their source; 1 failed"
    }
    payload.setdefault("legend", {})["citations"] = {
        "statuses": [
            {
                "status": "verified",
                "meaning": "its DOI resolves and the record matches.",
            },
            {"status": "suspect", "meaning": "not checked against its source."},
            {
                "status": "failed",
                "meaning": "its DOI does not resolve or the record differs.",
            },
        ]
    }
    registry.write_text(json.dumps(payload))
    return len(payload["claims"])


def _observe(browser):
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=2,
        is_mobile=True,
        has_touch=True,
        extra_http_headers={"Authorization": "Bearer alice"},
    )
    shots = os.environ.get("LP_SCREENSHOT_DIR")
    tag = os.environ.get("LP_SCREENSHOT_TAG", "")
    try:
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice")
        page.locator(".lp-reader-evidence-toggle").click()
        totals = page.locator("#live-paper-trace-status .lp-claim-summary-totals")
        totals.wait_for()
        observed = {"totals": totals.inner_text()}
        page.locator(".lp-claim-filters:not([hidden])").wait_for()
        tab = page.locator("#lp-claim-type-citation")
        observed["tab"] = " ".join(tab.inner_text().split())
        tab.click()
        rows = page.locator(".lp-citations-list .lp-citation-row")
        rows.first.wait_for()
        observed["rows"] = [
            (row.get_attribute("data-citation-key"), row.get_attribute("data-status"))
            for row in rows.all()
        ]
        observed["status_line"] = page.locator(".lp-claim-filter-status").inner_text()
        if shots:
            Path(shots).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(Path(shots) / f"citations-tab-phone{tag}.png"))
        page.locator(".lp-citation-row[data-citation-key='smith2013']").click()
        source = page.locator("#lp-selection-panel .lp-citation-source")
        source.wait_for()
        observed["reference"] = source.locator(".lp-citation-reference").inner_text()
        observed["doi_href"] = source.locator(".lp-citation-doi-link").get_attribute(
            "href"
        )
        observed["fields"] = [
            (
                row.locator("th").inner_text(),
                row.locator(".lp-citation-match").inner_text(),
            )
            for row in source.locator(".lp-citation-fields tbody tr").all()
        ]
        if shots:
            page.screenshot(path=str(Path(shots) / f"citation-source-phone{tag}.png"))
        return observed
    finally:
        context.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


@pytest.fixture
def observed(evidence_host, mounted_browser):
    claims = _prepare(evidence_host)
    return claims, _observe(mounted_browser)


def test_totals_line_counts_claims_and_citations_apart(observed):
    # Arrange
    claims, seen = observed
    # Act
    text = seen["totals"]
    # Assert
    expected_claims = f"{claims} claim" + ("" if claims == 1 else "s")
    assert text == f"{expected_claims} · 3 citations"


def test_citations_tab_shows_verified_over_total(observed):
    # Arrange
    _, seen = observed
    # Act
    label = seen["tab"]
    # Assert
    assert label == "Citations (1/3)"


def test_citations_tab_lists_every_citation_with_its_state(observed):
    # Arrange
    _, seen = observed
    # Act
    rows = seen["rows"]
    # Assert
    assert rows == [
        ("kucsko2013", "verified"),
        ("doe2020", "suspect"),
        ("smith2013", "failed"),
    ]


def test_citations_tab_shows_the_registry_summary(observed):
    # Arrange
    _, seen = observed
    # Act
    line = seen["status_line"]
    # Assert
    assert line == "3 citations, 2 checked against their source; 1 failed"


def test_source_view_shows_the_formatted_reference(observed):
    # Arrange
    _, seen = observed
    # Act
    reference = seen["reference"]
    # Assert
    assert reference == "Smith, J. (2013). An entirely different title."


def test_source_view_links_the_doi(observed):
    # Arrange
    _, seen = observed
    # Act
    href = seen["doi_href"]
    # Assert
    assert href == "https://doi.org/10.1038/nature12373"


def test_source_view_compares_each_field(observed):
    # Arrange
    _, seen = observed
    # Act
    fields = seen["fields"]
    # Assert
    assert fields == [
        ("Title", "differs"),
        ("First author", "differs"),
        ("Year", "match"),
    ]


def test_source_view_tells_the_time_of_the_check_in_the_readers_own_time(
    evidence_host, mounted_browser  # noqa: F811
):
    # Arrange: checked at 01:02 UTC.
    _prepare(evidence_host)
    # Act
    with _reader(mounted_browser, 1_440, 900, timezone_id="Asia/Tokyo") as page:
        page.locator("#lp-claim-type-citation").click()
        page.locator(".lp-citation-row[data-citation-key='kucsko2013']").click()
        facts = page.locator(".lp-citation-facts").first.inner_text()
    # Assert
    assert facts == "Looked up in crossref-local, checked 2026-12-07 10:02"
