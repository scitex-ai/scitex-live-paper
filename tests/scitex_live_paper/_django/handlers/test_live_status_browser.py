"""The open reader follows its sources live, in Chromium (no mocks).

A real mounted Django server, the real reader, real files: the banner says
how far the numbers are checked; a newer project source turns it into "new numbers
are available" with a Rebuild button that POSTs the changed claims to the
host; a changed bundle source then shows the broken chain and the claim's
row chip -- each change seen when the tab comes back into view, without a
reload.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from django.http import HttpResponse, JsonResponse
from django.test import override_settings
from django.urls import include, path
from django.views.decorators.csrf import csrf_exempt

from scitex_live_paper import BundleContext, BundleSource, mount

from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evidence"))
from test_live_check import (  # noqa: E402
    make_recorded_project,
    write_live_report,
    write_report,
)

ROWS = """() => [...document.querySelectorAll('.lp-claim[data-claim-id]')]
  .map((row) => row.dataset.claimId + ':' + row.dataset.presentGroup)"""
RECHECK = "() => document.dispatchEvent(new Event('visibilitychange'))"


@pytest.fixture
def live_host(tmp_path):
    project, bundle = make_recorded_project(tmp_path)
    requests = []

    @csrf_exempt
    def rebuild(request):
        requests.append(json.loads(request.body))
        return JsonResponse({"version": "v2"}, status=202)

    context = BundleContext(
        source=BundleSource.from_directory(bundle),
        resource_root=project,
        rebuild_url="/host/rebuild",
        api_base="/mounted/paper/api/",
    )
    urlconf = type("LiveBrowserURLConf", (), {"urlpatterns": [
        path("host/rebuild", rebuild),
        path("mounted/paper/", include(mount(resolver=lambda request, **_: context))),
    ]})
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]):
        yield project, bundle, requests


def test_the_open_reader_shows_new_numbers_and_a_broken_chain_live(live_host, mounted_browser):
    # Arrange
    project, bundle, requests = live_host
    with _reader(mounted_browser, 1_280, 800) as page:
        banner = page.locator("#live-paper-live-status")
        # All well: no banner over the paper, one quiet line in the claims pane.
        page.wait_for_selector("#live-paper-live-checked")
        intact = page.locator("#live-paper-live-checked").inner_text()
        intact_banner_hidden = banner.is_hidden()
        page.wait_for_selector('.lp-claim[data-claim-id="F01"][data-present-group="verified"]')
        chips = page.evaluate(ROWS)
        _shot(page, "live-status-intact")
        # Act 1: the project gets a newer source; the reader looks again.
        (project / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
        page.evaluate("() => { document.getElementById('live-paper-root').lang = 'ja'; }")
        page.evaluate(RECHECK)
        page.wait_for_selector('#live-paper-live-status[data-state="update"]')
        update = banner.inner_text()
        _shot(page, "live-status-update")
        page.evaluate("() => { location.hash = 'claim-F01'; }")
        page.wait_for_selector(".lp-claim-detail .lp-present-newer")
        newer = page.locator(".lp-claim-detail .lp-present").inner_text()
        kept = page.locator(".lp-claim-detail .lp-present").get_attribute("data-group")
        _shot(page, "live-status-newer-file")
        page.get_by_role("button", name="作り直す").click()
        page.wait_for_function(
            "document.querySelector('.lp-live-status-rebuild span').textContent !== ''")
        requested = page.locator(".lp-live-status-rebuild span").inner_text()
        # Act 2: the paper's own copy of a source is written to.
        (bundle / "sources" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
        page.evaluate(RECHECK)
        page.wait_for_selector('#live-paper-live-status[data-state="broken"]')
        broken = banner.inner_text()
        # The request already sent stays acknowledged across the re-draw.
        still_requested = page.locator(".lp-live-status-rebuild button").is_disabled()
        _shot(page, "live-status-broken")
        errors = page.lp_errors
    # Assert
    assert (
        "All 2 claims: the files they rest on are unchanged since the record" in intact and intact_banner_hidden,
        sorted(set(chips)),
        "新しい数値があります" in update and "data/gdp.csv" in update and "F01" in update,
        ("gdp.csv は、その後更新されました" in newer, kept),
        requests,
        "新しい版として作られ" in requested,
        "記録のあとに変わったファイル：jobs.csv" in broken and "F02: jobs.csv" in broken,
        still_requested,
        errors,
    ) == (
        True, ["F01:verified", "F02:verified"], True, (True, "verified"),
        [{"claim_ids": ["F01"], "sources": ["data/gdp.csv"]}],
        True, True, True, [],
    ), (intact, update, broken)


def test_a_long_broken_list_leaves_the_paper_in_view(live_host, mounted_browser):
    # Arrange
    # As on a real paper: hundreds of claims rest on one source, and it has changed.
    project, bundle, _ = live_host
    claims = json.loads((bundle / "claims.json").read_text())["claims"]
    many = [{**claims[1], "claim_id": f"G{n:03d}"} for n in range(300)]
    (bundle / "claims.json").write_text(json.dumps({"claims": claims + many}))
    write_report(project, bundle)
    (bundle / "sources" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
    # Act
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector('#live-paper-live-status[data-state="broken"]')
        page.wait_for_selector(".lp-pdf-page-slot")
        lead = page.locator("#live-paper-live-status").inner_text()
        banner = page.locator("#live-paper-live-status").bounding_box()
        paper_top = page.locator(".lp-pdf-page-slot").first.bounding_box()["y"]
        _shot(page, "live-status-long-list")
    # Assert
    assert ("Changed since the record: jobs.csv" in lead and "301 of 302 claims" in lead, banner["height"] <= 200, paper_top < 500) == (True, True, True), (
        lead, banner, paper_top)


def test_the_line_and_the_chips_claim_no_more_than_was_compared(live_host, mounted_browser):
    # Arrange
    # One number compared, one the provider could not check.
    project, bundle, _ = live_host
    write_report(project, bundle, F02={"state": "not_checkable", "reason": "Cannot be read."})
    # Act
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector("#live-paper-live-checked")
        line = page.locator("#live-paper-live-checked")
        text, checked = line.inner_text(), line.get_attribute("data-checked")
        page.wait_for_selector('.lp-claim[data-claim-id="F02"][data-present-group="suspect"]')
        chips = page.evaluate(ROWS)
        _shot(page, "live-status-partly-checked")
    # Assert
    assert ("All" not in text and "1 unchanged since the record; 1 not confirmed" in text, checked, sorted(set(chips))) == (
        True, "partly", ["F01:verified", "F02:suspect"]), text


def test_a_copy_without_its_sources_is_as_of_the_record(tmp_path, mounted_browser):
    # Arrange: the paper alone -- no project, and its sources are not shipped.
    _project, bundle = make_recorded_project(tmp_path)
    (bundle / "provenance.yaml").unlink()
    for source in (bundle / "sources").iterdir():
        source.unlink()
    context = BundleContext(source=BundleSource.from_directory(bundle), api_base="/mounted/paper/api/")
    urlconf = type("AloneURLConf", (), {"urlpatterns": [
        path("mounted/paper/", include(mount(resolver=lambda request, **_: context)))]})
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]):
        # Act
        with _reader(mounted_browser, 1_280, 800) as page:
            page.wait_for_selector('.lp-claim[data-claim-id="F02"][data-present-group="recorded"]')
            line = page.locator("#live-paper-live-checked")
            text, checked = line.inner_text(), line.get_attribute("data-checked")
            chips = page.evaluate("""() => [...document.querySelectorAll('.lp-claim[data-claim-id] > .lp-claim-present')]
              .map((c) => c.textContent)""")
            _shot(page, "live-status-without-sources")
    # Assert
    assert (set(chips), checked, "2 as of the record" in text, "For the authors" in text) == (
        {"As of the record"}, "unavailable", True, True), text


def test_a_claim_resting_on_another_has_the_state_of_its_files(live_host, mounted_browser):
    # Arrange: F02 cites no file; it rests on F01, whose copy has changed.
    project, bundle, _ = live_host
    claims = json.loads((bundle / "claims.json").read_text())
    listed = claims["claims"] if isinstance(claims, dict) else claims
    second = next(c for c in listed if c["claim_id"] == "F02")
    for key in ("source_file", "source_hash", "project_source"):
        second.pop(key, None)
    second["supports"] = ["F01"]
    (bundle / "claims.json").write_text(json.dumps(claims))
    write_report(project, bundle)
    (bundle / "sources" / "gdp.csv").write_text("other\n")
    # Act
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector('.lp-claim[data-claim-id="F02"][data-present-group="changed"]')
        rows = page.evaluate(ROWS)
    # Assert
    assert sorted(rows) == ["F01:changed", "F02:changed"]


@pytest.fixture
def provider_host(tmp_path):
    """A host whose provider re-reads the values on GET live_url (writes the live report)."""
    project, bundle = make_recorded_project(tmp_path)
    calls = []

    def live(request):
        calls.append(request.method)
        return JsonResponse(write_live_report(project, bundle))

    context = BundleContext(
        source=BundleSource.from_directory(bundle),
        resource_root=project,
        live_url="/host/live",
        api_base="/mounted/paper/api/",
    )
    urlconf = type("ProviderBrowserURLConf", (), {"urlpatterns": [
        path("host/live", live),
        path("mounted/paper/", include(mount(resolver=lambda request, **_: context))),
    ]})
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]):
        yield project, calls


def test_the_reader_shows_old_and_new_numbers_from_the_providers_live_report(
    provider_host, mounted_browser
):
    # Arrange
    project, calls = provider_host
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector("#live-paper-live-checked")
        # Act: the project's source now holds another number.
        (project / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
        page.evaluate("() => { document.getElementById('live-paper-root').lang = 'ja'; }")
        page.evaluate(RECHECK)
        page.wait_for_selector('#live-paper-live-status[data-state="broken"]')
        text = page.locator("#live-paper-live-status").inner_text()
        chip = page.locator('.lp-claim[data-claim-id="F01"] > .lp-claim-present').first.inner_text()
        _shot(page, "live-status-provider-numbers")
        errors = page.lp_errors
    # Assert: 数値が一致しない with both numbers, and the new numbers offered.
    assert (
        "F01: 数値が一致しない (記事 101.5、元資料 102)" in text,
        "新しい数値があります" in text and "data/gdp.csv: 記事 101.5、元資料 102" in text,
        chip,
        set(calls),
        errors,
    ) == (True, True, "不一致", {"GET"}, []), text


@pytest.fixture
def button_only_host(tmp_path):
    """A host that lets the reader check only from its 再確認 button."""
    project, bundle = make_recorded_project(tmp_path)
    context = BundleContext(
        source=BundleSource.from_directory(bundle),
        resource_root=project,
        live_check_triggers=("button",),
        api_base="/mounted/paper/api/",
    )
    urlconf = type("ButtonOnlyURLConf", (), {"urlpatterns": [
        path("mounted/paper/", include(mount(resolver=lambda request, **_: context))),
    ]})
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]):
        yield project, bundle


def test_with_only_the_button_trigger_the_reader_checks_when_asked(button_only_host, mounted_browser):
    # Arrange
    project, bundle = button_only_host
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector("#live-paper-live-recheck button")
        page.evaluate(RECHECK)  # not a trigger here: nothing is checked
        page.wait_for_timeout(500)
        before = page.locator("#live-paper-live-checked").count()
        rows = page.evaluate(ROWS)
        (bundle / "sources" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
        # Act
        page.evaluate("() => { document.getElementById('live-paper-root').lang = 'ja'; }")
        page.get_by_role("button", name="Re-check").click()
        page.wait_for_selector('#live-paper-live-status[data-state="broken"]')
        when = page.locator(".lp-live-recheck-when").inner_text()
        broken = page.locator("#live-paper-live-status").inner_text()
        _shot(page, "live-status-recheck-button")
        errors = page.lp_errors
    # Assert
    assert (before, sorted(rows), "F02: jobs.csv" in broken, when.startswith("最終確認"), errors) == (
        0, ["F01:recorded", "F02:recorded"], True, True, []), (broken, when)


UNANSWERED = "#live-paper-live-unanswered"


@pytest.fixture
def silent_host(tmp_path):
    """A host whose live check never answers: the server refuses it."""
    project, bundle = make_recorded_project(tmp_path)
    context = BundleContext(
        source=BundleSource.from_directory(bundle), resource_root=project, api_base="/mounted/paper/api/"
    )
    urlconf = type("SilentLiveURLConf", (), {"urlpatterns": [
        path("mounted/paper/api/live-status", lambda request: HttpResponse(status=503)),
        path("mounted/paper/", include(mount(resolver=lambda request, **_: context))),
    ]})
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]):
        yield


def _all_claims(page):
    page.locator("#lp-all-claims-tab").click()
    return page.locator(UNANSWERED)


def test_a_reader_never_checked_says_its_states_are_those_of_the_writing(silent_host, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector(UNANSWERED, state="attached")
        # Act
        shown = _all_claims(page).inner_text()
        _shot(page, "live-status-unanswered")
    # Assert
    assert shown == "The live check gave no answer. These are the states of the time of writing."


def test_a_check_that_fails_later_names_the_time_of_the_last_answer(live_host, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector("#live-paper-live-checked", state="attached")
        page.evaluate("() => { document.getElementById('live-paper-root').lang = 'ja'; }")
        page.route("**/api/live-status*", lambda route: route.abort())
        # Act
        page.evaluate(RECHECK)
        page.wait_for_selector(UNANSWERED, state="attached")
        shown = _all_claims(page).inner_text()
        _shot(page, "live-status-unanswered-later")
    # Assert
    assert re.fullmatch(r"再確認できませんでした。.*\d+:\d+.* 時点の状態です。", shown), shown


def test_the_line_goes_away_when_a_check_answers_again(live_host, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1_280, 800) as page:
        page.wait_for_selector("#live-paper-live-checked", state="attached")
        page.route("**/api/live-status*", lambda route: route.abort())
        page.evaluate(RECHECK)
        page.wait_for_selector(UNANSWERED, state="attached")
        page.unroute("**/api/live-status*")
        # Act
        page.evaluate(RECHECK)
        page.wait_for_selector(UNANSWERED, state="detached")
        left = page.locator(UNANSWERED).count()
    # Assert
    assert left == 0


def test_the_canvas_pdf_js_measures_with_is_not_shown(live_host, mounted_browser):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, 1_280, 800) as page:
        # Act
        page.wait_for_selector(".hiddenCanvasElement", state="attached")
        shown = page.locator(".hiddenCanvasElement").first.is_visible()
        _shot(page, "no-black-box")
    # Assert
    assert not shown
