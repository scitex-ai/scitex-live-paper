"""The open reader follows its sources live, in Chromium (no mocks).

A real mounted Django server, the real reader, real files: the banner says
all numbers are checked; a newer project source turns it into "new numbers
are available" with a Rebuild button that POSTs the changed claims to the
host; a vanished bundle source then shows the broken chain and the claim's
row chip -- each change seen when the tab comes back into view, without a
reload.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from django.http import JsonResponse
from django.test import override_settings
from django.urls import include, path
from django.views.decorators.csrf import csrf_exempt

from scitex_live_paper import BundleContext, BundleSource, mount

from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from test_live_check import make_project  # noqa: E402

RECHECK = "() => document.dispatchEvent(new Event('visibilitychange'))"


@pytest.fixture
def live_host(tmp_path):
    project, bundle = make_project(tmp_path)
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
        page.wait_for_selector('.lp-claim[data-claim-id="F01"] .lp-claim-live')
        chips = page.evaluate("""() => [...document.querySelectorAll('.lp-claim[data-claim-id] .lp-claim-live')]
          .map((c) => c.closest('.lp-claim').dataset.claimId + ':' + c.dataset.status)""")
        _shot(page, "live-status-intact")
        # Act 1: the project gets a newer source; the reader looks again.
        (project / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
        page.evaluate("() => { document.documentElement.lang = 'ja'; }")
        page.evaluate(RECHECK)
        page.wait_for_selector('#live-paper-live-status[data-state="update"]')
        update = banner.inner_text()
        _shot(page, "live-status-update")
        page.get_by_role("button", name="作り直す").click()
        page.wait_for_function(
            "document.querySelector('.lp-live-status-rebuild span').textContent !== ''")
        requested = page.locator(".lp-live-status-rebuild span").inner_text()
        # Act 2: the paper's own copy of a source disappears.
        (bundle / "sources" / "jobs.csv").unlink()
        page.evaluate(RECHECK)
        page.wait_for_selector('#live-paper-live-status[data-state="broken"]')
        broken = banner.inner_text()
        # The request already sent stays acknowledged across the re-draw.
        still_requested = page.locator(".lp-live-status-rebuild button").is_disabled()
        _shot(page, "live-status-broken")
        errors = page.lp_errors
    # Assert
    assert (
        "All 2 numbers checked" in intact and intact_banner_hidden,
        sorted(set(chips)),
        "新しい数値があります" in update and "data/gdp.csv" in update and "F01" in update,
        requests,
        "新しい版として作られ" in requested,
        "根拠のつながりが切れています" in broken and "F02: 元資料がない" in broken,
        still_requested,
        errors,
    ) == (
        True, ["F01:verified", "F02:verified"], True,
        [{"claim_ids": ["F01"], "sources": ["data/gdp.csv"]}],
        True, True, True, [],
    ), (intact, update, broken)
