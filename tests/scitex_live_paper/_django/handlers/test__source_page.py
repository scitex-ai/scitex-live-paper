"""A claim's ``source_page``: only a page of an app on the same site, as a browser reads the address."""

from __future__ import annotations

import json
import logging

import pytest

from scitex_live_paper._django.handlers._source_page import LABEL_LENGTH, read_source_page

from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture

GOOD = "/apps/seri/runs/4f/?project=a%2Fb&answer=q1:up#survey-answer"
#: Refused by the server and by the page alike (see test_claims_source_page_browser.py).
BAD = [
    "/apps/../admin",
    "/apps/%2e%2e/admin",
    "/apps/seri/%2E./.%2e/admin",
    "/apps/seri/..",
    "/apps/seri%2f..%2f..%2fadmin",
    "/apps/seri/..%5c..%5cadmin",
    "/apps/seri/%0d%0aSet-Cookie:x",
    "/apps/seri\u2215..\u2215admin",
    "\uff0fapps\uff0fseri",
    "/\\host/apps/seri",
    "/apps\\..\\admin",
    "//host/apps/seri/",
    "//user:word@host/apps/seri/",
    "https://host/apps/seri/",
    "https:/apps/seri/",
    "javascript:alert(1)",
    "/ap\tps/seri/",
    "/apps/se\nri/",
    " /apps/seri/",
    "/apps/",
    "/apps//host/",
    "/admin/",
    "apps/seri/",
    "",
    "/apps/seri/" + "x" * 2000,
    None,
    7,
    ["/apps/seri/"],
]


def test_a_page_of_an_app_is_read_with_its_app():
    # Arrange
    value = {"url": GOOD, "label": "元の用紙を見る"}
    # Act
    page = read_source_page(value)
    # Assert
    assert page == {"url": GOOD, "app": "seri", "label": "元の用紙を見る"}


@pytest.mark.parametrize("url", BAD, ids=lambda url: ascii(url)[:40])
def test_every_other_address_drops_the_field(url):
    # Arrange
    value = {"url": url, "label": "x"}
    # Act
    page = read_source_page(value)
    # Assert
    assert page is None


@pytest.mark.parametrize("value", [None, "/apps/seri/", [], {}, {"label": "x"}])
def test_a_value_of_another_form_drops_the_field(value):
    # Arrange
    read = read_source_page
    # Act
    page = read(value)
    # Assert
    assert page is None


@pytest.mark.parametrize(
    "label, shown",
    [
        ("a" * 41, "a" * (LABEL_LENGTH - 1) + "…"),
        ("a" * 40, "a" * 40),
        ("  two\n lines\t", "two lines"),
        ("abc\u202edef", "abc def"),
        ("\u2713 確認済み", "確認済み"),
        ("\u2705\u2714\ufe0f 元の用紙 \u2611", "元の用紙"),
        ("\u2714\ufe0f", None),
        ("", None),
        (5, None),
    ],
)
def test_a_label_is_short_plain_text(label, shown):
    # Arrange
    value = {"url": GOOD, "label": label}
    # Act
    page = read_source_page(value)
    # Assert
    assert page.get("label") == shown


def _claim_with(host, value):
    """The first claim of the served bundle, stating ``source_page``."""
    path = next(p for p in host.roots["alice"].rglob("claims.json") if "claim_a1b2c3d4e5f6" in p.read_text())
    stored = json.loads(path.read_text())
    claims = stored["claims"] if isinstance(stored, dict) else stored
    claims = list(claims.values()) if isinstance(claims, dict) else claims
    next(c for c in claims if c["claim_id"] == "claim_a1b2c3d4e5f6")["source_page"] = value
    path.write_text(json.dumps(stored))
    answer = get(host, "api/claims").json()["claims"]
    return next(c for c in answer if c["claim_id"] == "claim_a1b2c3d4e5f6")


def _links(path):
    return {"file": "/alice/demo/blob/" + path.as_posix(), "folder": "/alice/demo/"}


def test_the_claim_carries_its_page_behind_a_host(evidence_host):  # noqa: F811
    # Arrange
    evidence_host.navigation["alice"] = _links
    # Act
    claim = _claim_with(evidence_host, {"url": GOOD})
    # Assert
    assert (claim["source_page"], "source_page" in claim["extras"]) == ({"url": GOOD, "app": "seri"}, False)


def test_a_reader_without_a_host_leaves_it_out(evidence_host):  # noqa: F811
    # Arrange
    value = {"url": GOOD}
    # Act
    claim = _claim_with(evidence_host, value)
    # Assert
    assert "source_page" not in claim and "source_page" not in claim["extras"]


def test_a_wrong_value_drops_the_field_with_one_line_and_keeps_the_claim(evidence_host, caplog):  # noqa: F811
    # Arrange
    evidence_host.navigation["alice"] = _links
    # Act
    with caplog.at_level(logging.WARNING):
        claim = _claim_with(evidence_host, {"url": "/apps/../admin"})
    # Assert
    said = [record for record in caplog.records if "source_page" in record.getMessage()]
    assert (claim["claim_id"], "source_page" in claim, len(said)) == ("claim_a1b2c3d4e5f6", False, 1)
