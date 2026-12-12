"""One review packet serves every claim, and the reader page never parses the report.

A large paper's evidence report runs to tens of megabytes and 900 claims;
building its review packet (copy, validate, index) takes seconds. The reader
page itself only needs to know whether the claims sit in manuscript text, so
it reads that from the bundle's claim list; the report is parsed and the
packet built when a claim's evidence is first opened, then reused for every
other claim until the report file changes. A real bundle on disk, real
requests, no mocks.
"""

from __future__ import annotations

import json
import os

import pytest

pytest.importorskip("django")

from django.test import RequestFactory
from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django import _evidence_request
from scitex_live_paper._django._evidence_request import (
    manuscript_url,
    request_evidence,
)

from .handlers.test_evidence_pages import make_report


def _bundle(root, report=True):
    root.mkdir()
    claim = {"claim_id": "value", "file_path": "paper.tex", "claim_type": "value"}
    (root / "claims.json").write_text(json.dumps({"claims": [claim]}))
    (root / "manuscript.tex").write_text("The value is 20.\n")
    if report:
        (root / "evidence-report.json").write_text(json.dumps(make_report()))
    return root


def _request(root, **query):
    request = RequestFactory().get("/api/dag", query)
    request.live_paper_context = BundleContext(source=BundleSource.from_directory(root))
    return request


def _parsed(root):
    return any(key[0] == str(root) for key in _evidence_request._REPORTS)


def test_one_packet_serves_every_claim_until_the_report_changes(tmp_path):
    # Arrange
    root = _bundle(tmp_path / "bundle")
    report = root / "evidence-report.json"

    # Act: two claim requests, then the report is rewritten.
    _, first = request_evidence(_request(root, claim_id="value"))
    _, second = request_evidence(_request(root, claim_id="other"))
    rewritten = make_report()
    rewritten["claims"][0]["reason"] = "Recorded evidence was updated"
    report.write_text(json.dumps(rewritten))
    stamp = os.stat(report).st_mtime_ns + 1_000_000
    os.utime(report, ns=(stamp, stamp))
    _, third = request_evidence(_request(root, claim_id="value"))

    # Assert
    reasons = [
        entry["reason"]
        for packet in (first, third)
        for group in ("needs_inspection", "supported")
        for entry in packet.get(group) or ()
    ]
    assert (second is first, third is first, reasons) == (
        True,
        False,
        ["Recorded source value differs", "Recorded evidence was updated"],
    )


def test_the_reader_page_offers_the_html_without_parsing_the_report(tmp_path):
    # Arrange
    root = _bundle(tmp_path / "bundle")

    # Act
    url = manuscript_url(_request(root), inline=True)

    # Assert: the claims sit in paper.tex, and the report was not read.
    assert (url, _parsed(root)) == ("/api/paper.html?inline=1", False)


def test_without_a_report_the_reader_page_offers_no_html(tmp_path):
    # Arrange
    root = _bundle(tmp_path / "bundle", report=False)

    # Act
    url = manuscript_url(_request(root), inline=True)

    # Assert
    assert url is None
