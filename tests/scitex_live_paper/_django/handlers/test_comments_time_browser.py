"""A comment's time is told in the reader's own time zone, in Chromium (no mocks)."""

from __future__ import annotations

import json

import pytest
from scitex_live_paper._comments import COMMENTS_FILENAME, COMMENTS_SCHEMA

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader


@pytest.mark.parametrize("locale", ["en-US", "ja-JP"])
def test_a_comment_shows_the_readers_own_time(evidence_host, mounted_browser, locale):  # noqa: F811
    # Arrange: written at 15:12 UTC.
    entry = {"id": "c_1", "body": "Please check.", "target": {"page": 1}, "created_at": "2026-12-24T15:12:30+00:00"}
    (evidence_host.roots["alice"] / COMMENTS_FILENAME).write_text(
        json.dumps({"schema": COMMENTS_SCHEMA, "comments": [entry]})
    )
    # Act
    with _reader(mounted_browser, 1_440, 900, locale=locale, timezone_id="Asia/Tokyo") as page:
        page.locator("#lp-comments-tab").click()
        shown = page.locator(".rpdf-discussion-byline time").inner_text()
    # Assert
    assert shown.strip(" ·") == "2026-12-25 00:12"
