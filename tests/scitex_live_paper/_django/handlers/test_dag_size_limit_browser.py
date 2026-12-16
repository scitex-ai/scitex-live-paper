"""A paper resource over its size limit is said plainly (no mocks).

The server's 413 carries the limit and the file's size; the reader turns it
into one short line in the pane that asked (the claim summary, the evidence
graph) instead of "dag request failed: 413". A proxy's 502 without JSON reads
as "server busy" with a Try again button.
"""

from __future__ import annotations

import json

from django.test import override_settings
from scitex_live_paper import BundleContext, BundleSource

from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper

LIMIT = 64
KIB = 1024


def _shown(size):
    """A size as the reader words it (request-errors.js formatBytes)."""
    if size >= KIB * KIB:
        return f"{round(size / (KIB * KIB))} MB"
    if size >= KIB:
        return f"{round(size / KIB)} kB"
    return f"{size} bytes"


def _canonical_report(host):
    """Serve the bundle's own evidence-report.json (the file the limit applies to)."""
    root = _twelve_page_paper(host)
    report = root / "evidence-report.json"
    report.write_text(json.dumps(host.reports["alice"]))
    host.contexts["alice"] = BundleContext(
        source=BundleSource.from_directory(root),
        resource_root=root,
        api_base="/mounted/paper/api/",
    )
    return report.stat().st_size


def test_a_size_refusal_names_the_limit_and_the_size(evidence_host):
    # Arrange
    size = _canonical_report(evidence_host)
    # Act
    with override_settings(SCITEX_LIVE_PAPER_MAX_REPORT_BYTES=LIMIT):
        review = get(evidence_host, "review.json")
        dag = get(evidence_host, "api/dag", claim_id="value")
    # Assert: both are JSON with the code, the limit and the file's size.
    expected = {
        "error": "Paper resource exceeds its size limit",
        "code": "too_large",
        "limit_bytes": LIMIT,
        "size_bytes": size,
    }
    assert (review.status_code, review.json(), dag.status_code, dag.json()) == (
        413,
        expected,
        413,
        expected,
    )


def test_the_reader_says_the_evidence_is_too_large(evidence_host, mounted_browser):
    # Arrange: an evidence report over a tiny limit.
    size = _canonical_report(evidence_host)
    with override_settings(SCITEX_LIVE_PAPER_MAX_REPORT_BYTES=LIMIT):
        with _reader(mounted_browser, 1280, 800) as page:
            # Act: the claim summary loads; then open the claim from its mark.
            banner = page.locator("#live-paper-trace-status .lp-request-error")
            banner.wait_for()
            banner_text = banner.inner_text()
            page.locator("#live-paper-pdf .lp-rich-overlay").first.click()
            graph = page.locator("#live-paper-claims .lp-claim-dag-empty")
            graph.wait_for()
            graph_text = graph.inner_text()
            _shot(page, "size-limit-desktop")
            errors = page.lp_errors
    # Assert: plain words with both sizes, no raw status.
    expected = (
        "This paper's evidence data is too large to show "
        f"(limit {LIMIT} bytes, this file {_shown(size)})."
    )
    assert (banner_text, graph_text, "413" in banner_text + graph_text, errors) == (
        expected,
        expected,
        False,
        [],
    )


def test_the_size_message_on_a_phone(evidence_host, mounted_browser):
    # Arrange
    _canonical_report(evidence_host)
    with (
        override_settings(SCITEX_LIVE_PAPER_MAX_REPORT_BYTES=LIMIT),
        _reader(
            mounted_browser, 390, 844, "#claim-value", is_mobile=True, has_touch=True
        ) as page,
    ):
        # Act: the deep link opens the claim sheet below the paper.
        message = page.locator("#live-paper-claims .lp-claim-dag-empty")
        message.wait_for()
        visible = message.is_visible()
        text = message.inner_text()
        _shot(page, "size-limit-phone")
        # The same message in a Japanese reader (the page puts the active
        # language on the reader root, #live-paper-root[lang]).
        page.evaluate("document.getElementById('live-paper-root').lang = 'ja'")
        page.get_by_role("tab", name="All claims", exact=False).tap()
        page.locator("#live-paper-claims").get_by_role("button", name="value", exact=True).tap()
        page.wait_for_function(
            "document.querySelector('#live-paper-claims .lp-claim-dag-empty')"
            "?.textContent.startsWith('この論文の根拠データが大きすぎて')"
        )
        japanese = message.inner_text()
        _shot(page, "size-limit-phone-ja")
        errors = page.lp_errors
    # Assert
    assert (
        visible,
        text.startswith("This paper's evidence data is too large"),
        japanese.startswith(
            "この論文の根拠データが大きすぎて表示できません（上限 64 bytes、"
        ),
        errors,
    ) == (
        True,
        True,
        True,
        [],
    )


def test_a_busy_proxy_reads_as_busy_with_a_retry(evidence_host, mounted_browser):
    # Arrange: the proxy in front of the reader answers the graph with a 502 page.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.route(
            "**/api/dag?*",
            lambda route: route.fulfill(
                status=502, content_type="text/html", body="<html>Bad Gateway</html>"
            ),
        )
        # Act
        page.locator("#live-paper-pdf .lp-rich-overlay").first.click()
        line = page.locator("#live-paper-claims .lp-claim-dag-empty")
        line.wait_for()
        text = line.inner_text()
        retry = line.get_by_role("button", name="Try again")
        has_retry = retry.is_visible()
        # Retrying after the proxy recovers draws the graph.
        page.unroute("**/api/dag?*")
        retry.click()
        page.locator("#live-paper-claims .lp-claim-graph-title").wait_for()
        errors = page.lp_errors
    # Assert
    assert (
        text.startswith("The server is busy. Try again in a moment."),
        has_retry,
        errors,
    ) == (
        True,
        True,
        [],
    )
