"""The reader's stage notice: what this version of the paper is.

A bundle that states its lifecycle in ``state.yaml`` gets one line above the
manuscript, e.g. "Work in progress · Not peer-reviewed · paper-v0.1 · built
2026-12-03". A bundle that states nothing gets no notice. From ``accepted``
onward there is no notice (the header label says it).

No mocks: real bundles copied to ``tmp_path``, the real loader, the real
template, Django's ``RequestFactory``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytest.importorskip("django")

from django.test import RequestFactory
from scitex_live_paper import BundleContext, BundleSource, PaperState
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._django.views import viewer_page

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/bundle-min"

DRAFT_STATE = 'stage: draft\nversion: "paper-v0.1"\nbuilt_at: 2026-12-03\n'


def _bundle(tmp_path: Path, state: str | None) -> Path:
    root = tmp_path / "bundle"
    shutil.copytree(FIXTURE, root)
    if state is not None:
        (root / "state.yaml").write_text(state)
    return root


def _page(root: Path, *, from_bundle: bool = False, embed: bool = False) -> str:
    request = RequestFactory().get("/", {"embed": "1"} if embed else {})
    source = (
        BundleSource.from_bundle(bundle_module.load(root))
        if from_bundle
        else BundleSource.from_directory(root)
    )
    request.live_paper_context = BundleContext(source=source)
    return viewer_page(request).content.decode()


NOTICE = "Work in progress · Not peer-reviewed · paper-v0.1 · built 2026-12-03"


def test_draft_bundle_shows_the_stage_notice(tmp_path):
    # Arrange
    root = _bundle(tmp_path, DRAFT_STATE)
    # Act
    body = _page(root)
    # Assert
    assert NOTICE in body


def test_notice_shows_for_an_in_memory_bundle(tmp_path):
    # Arrange
    root = _bundle(tmp_path, DRAFT_STATE)
    # Act
    body = _page(root, from_bundle=True)
    # Assert
    assert NOTICE in body


def test_notice_shows_in_the_embed_shell(tmp_path):
    # Arrange
    root = _bundle(tmp_path, DRAFT_STATE)
    # Act
    body = _page(root, embed=True)
    # Assert
    assert 'id="live-paper-stage-notice"' in body


def test_bundle_without_state_yaml_has_no_notice(tmp_path):
    # Arrange
    root = _bundle(tmp_path, None)
    # Act
    body = _page(root)
    # Assert
    assert 'id="live-paper-stage-notice"' not in body


def test_accepted_bundle_has_no_notice(tmp_path):
    # Arrange
    root = _bundle(tmp_path, "stage: accepted\njournal: J\n")
    # Act
    body = _page(root)
    # Assert
    assert 'id="live-paper-stage-notice"' not in body


def test_page_without_a_bundle_has_no_notice():
    # Arrange
    request = RequestFactory().get("/")
    # Act
    body = viewer_page(request).content.decode()
    # Assert
    assert 'id="live-paper-stage-notice"' not in body


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (PaperState(stage="draft"), "Work in progress · Not peer-reviewed"),
        (
            PaperState(stage="preprint", version="v2"),
            "Preprint · Not peer-reviewed · v2",
        ),
        (
            PaperState(stage="in_review", built_at="2026-12-03T10:00:00Z"),
            "Under review · Not peer-reviewed · built 2026-12-03",
        ),
        (PaperState(stage="accepted"), None),
        (PaperState(stage="published"), None),
    ],
)
def test_reader_notice_text(state, expected):
    # Arrange
    # Act
    notice = state.reader_notice()
    # Assert
    assert notice == expected


def test_state_yaml_carries_version_and_built_date(tmp_path):
    # Arrange
    root = _bundle(tmp_path, DRAFT_STATE)
    # Act
    state = bundle_module.load(root).paper_state
    # Assert
    assert (state.version, state.built_at) == ("paper-v0.1", "2026-12-03")


def test_unquoted_numeric_version_is_refused(tmp_path):
    # Arrange
    root = _bundle(tmp_path, "stage: draft\nversion: 0.1\n")
    # Act
    raised = pytest.raises(bundle_module.BundleError)
    # Assert
    with raised:
        bundle_module.load(root)
