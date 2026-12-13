"""The reader's version line from the host's ``paper-version/1`` record.

When the host describes the paper's version from its repository's tags, the
one notice the reader shows (the same element on desktop and on a phone) is
that version's label, and its tags open as a list with their dates. Without a
record, the bundle's own ``state.yaml`` notice stays.

No mocks: a real bundle copied to ``tmp_path``, the real loader and template,
Django's ``RequestFactory``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytest.importorskip("django")

from django.test import RequestFactory
from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django.views import viewer_page

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/bundle-min"


def _page(tmp_path: Path, version=None, state: str | None = None) -> str:
    root = tmp_path / "bundle"
    shutil.copytree(FIXTURE, root)
    if state is not None:
        (root / "state.yaml").write_text(state)
    request = RequestFactory().get("/")
    request.live_paper_context = BundleContext(
        source=BundleSource.from_directory(root), paper_version=version
    )
    return viewer_page(request).content.decode()


def _record(**fields):
    return {"schema": "paper-version/1", **fields}


def test_a_tagged_paper_shows_its_tag(tmp_path):
    # Arrange
    version = _record(tag="v1.2.0", changes=0)
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert ">v1.2.0</p>" in body


def test_an_untagged_paper_shows_work_in_progress(tmp_path):
    # Arrange
    version = _record(tag=None, changes=4)
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert ">Work in progress (no version tag)</p>" in body


def test_the_tags_open_as_a_list_with_their_dates(tmp_path):
    # Arrange
    version = _record(
        tag="v1.2.0",
        changes=2,
        tags=[
            {"name": "v1.2.0", "date": "2026-12-01T10:00:00+00:00"},
            {"name": "v1.1.0", "date": "2026-11-02T09:00:00+00:00"},
        ],
    )
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert (
        '<span class="lp-stage-tag">v1.1.0</span> <time datetime="2026-11-02T09:00:00+00:00">2026-11-02</time>'
        in body
    )


def test_the_version_replaces_the_state_yaml_notice(tmp_path):
    # Arrange: both a stated stage and a version record.
    version = _record(tag="v2", changes=0)
    # Act
    body = _page(tmp_path, version, state="stage: draft\n")
    # Assert
    assert "Not peer-reviewed" not in body
