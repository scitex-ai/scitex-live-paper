"""Host guidance on the empty state: BundleNotFound(title=, action_label=, action_url=).

Real RequestFactory requests through the real mount wrapper; no mocks.
"""

from __future__ import annotations

import pytest

pytest.importorskip("django")

from django.test import RequestFactory
from scitex_live_paper import BundleNotFound, mount


def _viewer(resolver):
    patterns, _ = mount(resolver)
    return next(p.callback for p in patterns if p.name == "viewer_page")


def _page(**guidance):
    def resolver(request, **kw):
        raise BundleNotFound("Compile it once to see it here.", **guidance)

    return _viewer(resolver)(RequestFactory().get("/")).content.decode()


def test_title_reaches_the_shell():
    # Arrange
    guidance = {"title": "Your paper is not compiled yet"}
    # Act
    html = _page(**guidance)
    # Assert
    assert 'data-empty-title="Your paper is not compiled yet"' in html


def test_action_label_reaches_the_shell():
    # Arrange
    guidance = {"action_label": "Open Writer", "action_url": "/apps/writer/"}
    # Act
    html = _page(**guidance)
    # Assert
    assert 'data-empty-action-label="Open Writer"' in html


def test_same_origin_action_url_reaches_the_shell():
    # Arrange
    guidance = {"action_label": "Open Writer", "action_url": "/apps/writer/?p=1"}
    # Act
    html = _page(**guidance)
    # Assert
    assert 'data-empty-action-url="/apps/writer/?p=1"' in html


@pytest.mark.parametrize(
    "url",
    ["https://evil.example/", "//evil.example/", "/\\evil.example", "javascript:x"],
)
def test_off_origin_action_url_is_dropped(url):
    # Arrange
    exc = BundleNotFound("x", action_label="Go", action_url=url)
    # Act
    kept = exc.action_url
    # Assert
    assert kept == ""


def test_plain_bundle_not_found_keeps_its_message():
    # Arrange
    exc = BundleNotFound("paper 'p' not in project 'x'")
    # Act
    message = str(exc)
    # Assert
    assert message == "paper 'p' not in project 'x'"


def test_no_guidance_renders_empty_attributes():
    # Arrange
    guidance = {}
    # Act
    html = _page(**guidance)
    # Assert
    assert 'data-empty-title=""' in html


def test_empty_state_module_never_suggests_an_absolute_path():
    # Arrange
    from pathlib import Path

    import scitex_live_paper

    module = (
        Path(scitex_live_paper.__file__).parent
        / "_django/static/live_paper/js/empty-state.js"
    )
    # Act
    text = module.read_text(encoding="utf-8")
    # Assert
    assert "absolute/path" not in text
