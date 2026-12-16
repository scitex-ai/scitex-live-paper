"""``api/live-status`` through a real mounted host (no mocks).

The host's context gives the project root (``resource_root``) and a
``rebuild_url``; a real file edit between two requests shows up in the
second answer.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.test import Client, override_settings
from django.urls import include, path

from scitex_live_paper import BundleContext, BundleSource, mount

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evidence"))
from test_live_check import make_project, write_live_report  # noqa: E402


@pytest.fixture
def host(tmp_path):
    project, bundle = make_project(tmp_path)
    context = BundleContext(
        source=BundleSource.from_directory(bundle),
        resource_root=project,
        rebuild_url="/hub/project/articles/rebuild",
        live_url="/hub/project/articles/live",
        live_check_triggers=("open", "manual", "interval:600", "bogus"),
        api_base="/mounted/paper/api/",
    )
    urlconf = type("LiveHostURLConf", (), {
        "urlpatterns": [path("mounted/paper/", include(mount(resolver=lambda request, **_: context)))],
    })
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver"]):
        yield SimpleNamespace(client=Client(), project=project, bundle=bundle)


def live_status(host) -> dict:
    response = host.client.get("/mounted/paper/api/live-status")
    assert response.status_code == 200
    return json.loads(response.content)


def test_the_reader_is_told_about_a_newer_source_and_where_to_rebuild(host):
    # Arrange
    before = live_status(host)
    (host.project / "data" / "gdp.csv").write_text("year,gdp\n2025,102.0\n")
    # Act
    after = live_status(host)
    # Assert
    assert (before["updates"], after["updates"], before["digest"] != after["digest"],
            after["rebuild_url"]) == (0, 1, True, "/hub/project/articles/rebuild")


def test_a_broken_chain_shows_on_the_next_request(host):
    # Arrange
    (host.bundle / "sources" / "jobs.csv").unlink()
    # Act
    status = live_status(host)
    # Assert
    assert (status["chain"], status["counts"]["source_missing"]) == ("broken", 1)


def test_the_bundle_report_supplies_value_mismatches(host):
    # Arrange: the provider rewrote its evidence report after a re-read.
    (host.bundle / "evidence-report.json").write_text(json.dumps({"claims": [
        {"claim_id": "F02", "state": "not_supported", "reason": "The source holds 1.19.",
         "stated_value": 1.21, "source": {"value": 1.19}}]}))
    # Act
    claims = {c["claim_id"]: c for c in live_status(host)["claims"]}
    # Assert
    assert (claims["F02"]["status"], claims["F02"]["source_value"]) == ("value_mismatch", 1.19)


def test_the_bundles_live_report_decides_the_numbers(host):
    # Arrange: the provider re-read the values after the project source changed.
    (host.project / "data" / "jobs.csv").write_text("month,ratio\n2026-10,1.19\n")
    write_live_report(host.project, host.bundle)
    # Act
    status = live_status(host)
    claim = {c["claim_id"]: c for c in status["claims"]}["F02"]
    # Assert
    assert (claim["status"], claim["update"]["cited_value"], claim["update"]["current_value"],
            status["live_url"]) == ("value_mismatch", 1.21, 1.19, "/hub/project/articles/live")


def test_the_reader_is_told_the_hosts_check_triggers(host):
    # Arrange
    url = "/mounted/paper/api/bundle-info"
    # Act
    info = json.loads(host.client.get(url).content)
    dashboard = json.loads(host.client.get("/mounted/paper/api/dashboard").content)
    # Assert: canonical names; "manual" is the button, unknown names dropped.
    assert (info["live_check_triggers"], dashboard["bundle"]["live_check_triggers"]) == (
        ["open", "button", "interval:600"], ["open", "button", "interval:600"])


def test_a_level_the_host_did_not_enable_is_not_granted(host):
    # Arrange: this host enables no extra levels (default 1 and 2).
    url = "/mounted/paper/api/live-status?level=4"
    # Act
    status = json.loads(host.client.get(url).content)
    info = json.loads(host.client.get("/mounted/paper/api/bundle-info").content)
    # Assert
    assert (status["level"], status["levels"], info["live_check_levels"], info["source_version"]) == (
        2, [1, 2], [1, 2], None)
