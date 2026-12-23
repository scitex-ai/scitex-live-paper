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


# ── The paper version beside the paper name, in <meta> and the evidence pane ──

COMMIT = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"


def _v2(**fields):
    return {"schema": "paper-version/2", **fields}


def test_the_header_shows_the_paper_version_beside_the_picker(tmp_path):
    # Arrange
    version = _v2(tag="v1.2.0", changes=0, commit=COMMIT, date="2026-12-01")
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert "data-lp-paper-version" in body and ">v1.2.0 · 2026-12-01</span>" in body


def test_the_page_metadata_names_the_paper_version(tmp_path):
    # Arrange
    version = _v2(tag=None, changes=3, commit=COMMIT, date="2026-12-14")
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert (
        '<meta name="scitex-paper-version" content="draft a1b2c3d · 2026-12-14">'
        in body
    )


def test_the_evidence_pane_names_the_paper_version(tmp_path):
    # Arrange
    version = _v2(tag=None, changes=3, commit=COMMIT, date="2026-12-14", dirty=True)
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert (
        '<p class="lp-panel-paper-version"><span data-lp-t>Paper version:</span> '
        "draft a1b2c3d (uncommitted edits) · 2026-12-14</p>"
    ) in body


def test_without_a_host_record_the_bundle_state_version_is_shown(tmp_path):
    # Arrange
    state = "stage: draft\nversion: paper-v0.3\nbuilt_at: 2026-12-03\n"
    # Act
    body = _page(tmp_path, None, state=state)
    # Assert
    assert ">paper-v0.3 · 2026-12-03</span>" in body


def test_without_any_record_the_page_shows_no_version(tmp_path):
    # Arrange: bundle-min records no version.
    version = None
    # Act
    body = _page(tmp_path, version)
    # Assert
    # Only <meta>, for programs: a reader would take "version unknown" for a fault.
    assert (
        '<meta name="scitex-paper-version" content="version unknown">' in body,
        body.count("version unknown"),
        "lp-panel-paper-version" in body,
    ) == (True, 1, False)


def test_an_older_snapshot_links_to_the_latest(tmp_path):
    # Arrange
    version = _v2(
        tag="v1.1.0",
        changes=0,
        latest={"label": "v1.2.0", "url": "/project/alice/live-paper/"},
    )
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert (
        'Older version; latest is</span> <a href="/project/alice/live-paper/">v1.2.0</a>'
        in body
    )


def test_the_latest_snapshot_has_no_older_notice(tmp_path):
    # Arrange
    version = _v2(tag="v1.2.0", changes=0, latest={"label": "v1.2.0", "url": "/p/"})
    # Act
    body = _page(tmp_path, version)
    # Assert
    assert "Older version" not in body
