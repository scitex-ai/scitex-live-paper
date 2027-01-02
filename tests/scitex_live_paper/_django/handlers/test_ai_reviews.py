"""The page of AI reviews through the authorized mount (real files and routes, no mocks)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from django.test import override_settings
from scitex_sdk.local import LocalProjectStorage
from scitex_live_paper._renderer._ai_reviews import FOLDER, WRITTEN_BY_AI

from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture

PAGE = "ai-reviews.html"
RECORD = {"file": "round-1.md", "title": "Round <1>", "date": "2026-12-24", "model": "Model & A"}


class OwnerStorage(LocalProjectStorage):
    def is_guest(self, request):
        return False


def authenticate_alice(request):
    if request.headers.get("Authorization") == "Bearer alice":
        return SimpleNamespace(is_authenticated=True, username="alice")
    return None


def name_records(root, *entries):
    (root / FOLDER).mkdir(parents=True, exist_ok=True)
    (root / FOLDER / "round-1.md").write_text("# Verdict\n\nThe method is sound. <script>alert(1)</script>\n")
    (root / FOLDER / "round-2.md").write_text("A second look.\n")
    # JSON is YAML
    (root / ".scitex/live-paper/config.yaml").write_text(json.dumps({"ai_reviews": list(entries)}))


def test_without_named_records_the_page_does_not_exist_and_no_link_names_it(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"])
    # Act
    page, reader = get(evidence_host, PAGE), get(evidence_host, "")
    # Assert
    assert (page.status_code, PAGE in reader.content.decode()) == (404, False)


def test_a_named_record_is_shown_under_the_line_that_an_ai_wrote_it(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"], RECORD, {**RECORD, "file": "round-2.md", "title": "Round 2"})
    # Act
    html = get(evidence_host, PAGE).content.decode()
    # Assert: once on the page and once above each record.
    assert (html.count(WRITTEN_BY_AI["en"]), "Round &lt;1&gt;" in html, "Model &amp; A" in html, "<script>alert" in html,
            "eer review" in html) == (3, True, True, False, False)


def test_the_reader_links_to_the_page_with_the_hosts_selectors(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"], RECORD)
    # Act
    reader = get(evidence_host, "").content.decode()
    # Assert
    assert f'href="/mounted/paper/{PAGE}?project=alice"' in reader


def test_a_japanese_reader_gets_the_page_in_japanese(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"], RECORD)
    # Act
    with override_settings(LANGUAGE_CODE="ja"):
        html = get(evidence_host, PAGE).content.decode()
    # Assert
    assert ('<html lang="ja">' in html, WRITTEN_BY_AI["ja"] in html, "AIによるレビュー" in html) == (True, True, True)


def test_who_may_not_read_the_paper_may_not_read_its_reviews(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["bob"], RECORD)
    # Act: Alice asks for Bob's.
    response = evidence_host.client.get("/mounted/paper/" + PAGE, {"project": "bob"})
    # Assert
    assert (response.status_code, b"Verdict" in response.content) == (403, False)


@pytest.mark.parametrize(("mode", "status", "said"), [("hub", 404, False), ("standalone", 200, True)])
def test_only_the_owners_own_server_says_which_record_is_missing(  # noqa: F811
    evidence_host, caplog, mode, status, said  # noqa: F811
):
    # Arrange
    root = evidence_host.roots["alice"]
    name_records(root, {**RECORD, "file": "round-9.md"})
    (root / "claims.json").write_text('{"claims": []}')
    # Act
    with override_settings(
        SCITEX_APP_MODE=mode,
        SCITEX_LOCAL_PROJECT_ROOT=root.parent,
        SCITEX_PROJECT_PROVIDER="scitex_sdk.local.LocalProjectProvider",
        SCITEX_PROJECT_STORAGE=OwnerStorage,
        SCITEX_API_AUTHENTICATOR=authenticate_alice,
    ):
        response = get(evidence_host, PAGE)
    # Assert
    assert (response.status_code, b"round-9.md is not there" in response.content, "round-9.md is not there" in caplog.text) == (
        status, said, True)


def test_the_page_loads_nothing_from_elsewhere_and_is_not_kept(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"], RECORD)
    # Act
    response = get(evidence_host, PAGE)
    # Assert
    assert (response["Content-Security-Policy"].startswith("default-src 'none'"), response["Cache-Control"]) == (
        True, "private, no-store")


def test_the_page_is_read_only(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"], RECORD)
    # Act
    response = evidence_host.client.post(f"/mounted/paper/{PAGE}?project=alice")
    # Assert
    assert (response.status_code, response["Allow"]) == (405, "GET, HEAD")


def test_the_download_for_verifiers_holds_no_record(evidence_host):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"], RECORD)
    # Act
    response = get(evidence_host, "bundle.zip")
    body = b"".join(response.streaming_content) if response.streaming else response.content
    # Assert
    assert (response.status_code, b"round-1.md" in body) == (200, False)


@pytest.mark.parametrize(("endpoint", "frames"), [
    (PAGE, ["frame-src 'self'"]), ("paper.html", ["frame-src 'self'"]), ("review.json", []), ("review.txt", []),
])
def test_only_pages_allow_a_frame_and_only_of_the_same_site(evidence_host, endpoint, frames):  # noqa: F811
    # Arrange
    name_records(evidence_host.roots["alice"], RECORD)
    # Act
    response = get(evidence_host, endpoint)
    rules = [rule.strip() for rule in response["Content-Security-Policy"].split(";")]
    # Assert: everything not named stays closed.
    assert (response.status_code, "default-src 'none'" in rules, [r for r in rules if r.startswith("frame-src")]) == (
        200, True, frames)
