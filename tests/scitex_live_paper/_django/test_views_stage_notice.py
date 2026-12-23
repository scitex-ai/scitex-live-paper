"""The reader's stage notice: what this version of the paper is.

A bundle that states its lifecycle in ``state.yaml`` gets one line above the
manuscript, e.g. "Work in progress · Not peer-reviewed · paper-v0.1 · built
2026-12-03". A bundle that states nothing gets no notice. From ``accepted``
onward there is no notice (the header label says it).

No mocks: real bundles copied to ``tmp_path``, the real loader, the real
template, Django's ``RequestFactory``.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

pytest.importorskip("django")

from django.test import RequestFactory
from scitex_live_paper import BundleContext, BundleSource, PaperState, PaperVersion
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._django.views import api_dispatch, viewer_page
from scitex_live_paper._paper_version import resolve_paper_version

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


VERSION_STATE = 'paper_version:\n  schema: paper-version/2\n  tag: "atami-v2"\n  date: "2026-12-23"\n'


def _notice(root: Path, host: dict | None = None) -> str:
    """The text of the line above the manuscript; empty without one."""
    request = RequestFactory().get("/")
    record = PaperVersion.from_mapping({"schema": "paper-version/2", **host}) if host else None
    request.live_paper_context = BundleContext(
        source=BundleSource.from_directory(root), paper_version=record
    )
    body = viewer_page(request).content.decode()
    if 'id="live-paper-stage-notice"' not in body:
        return ""
    return re.sub(r"<[^>]+>|\s+", " ", body.split('id="live-paper-stage-notice"', 1)[1][:600])


def test_the_line_names_the_version_the_article_states(tmp_path):
    # Arrange
    root = _bundle(tmp_path, VERSION_STATE)
    # Act
    line = _notice(root, {"tag": None, "changes": 40})
    # Assert
    assert ("atami-v2" in line, "no version tag" in line) == (True, False)


def test_every_place_of_a_page_names_the_same_version(tmp_path):
    """Meta tag, header, line above the manuscript, side panel, tag list and bundle-info: one record."""
    # Arrange
    root = _bundle(tmp_path, VERSION_STATE)
    tags = [{"name": "atami-v3", "date": "2026-12-24"}, {"name": "atami-v2", "date": "2026-12-23"}]
    host = PaperVersion.from_mapping({"schema": "paper-version/2", "tag": "atami-v3", "changes": 7, "tags": tags})
    request = RequestFactory().get("/")
    request.live_paper_context = BundleContext(source=BundleSource.from_directory(root), paper_version=host)
    one = resolve_paper_version(host, bundle_module.load(root).paper_state, root)
    # Act
    body = viewer_page(request).content.decode()
    places = {
        "meta": re.search(r'name="scitex-paper-version" content="([^"]*)"', body)[1],
        "header": re.search(r"<span[^>]*data-lp-paper-version[^>]*>([^<]*)<", body)[1].strip(),
        "line": re.search(r"<summary>([^<]*)</summary>", body.split("live-paper-stage-notice", 1)[1])[1],
        "panel": re.search(r"Paper version:</span>([^<]*)<", body)[1].strip(),
        "tags": re.findall(r'class="lp-stage-tag">([^<]*)<', body),
        "bundle-info": json.loads(api_dispatch(request, "api/bundle-info").content)["paper_version"],
    }
    # Assert
    assert places == {
        **dict.fromkeys(("meta", "header", "line", "panel"), one.label()),
        "tags": [tag.name for tag in one.tags],
        "bundle-info": one.to_dict(),
    }


def test_a_version_without_a_stage_says_nothing_about_review(tmp_path):
    # Arrange
    root = _bundle(tmp_path, VERSION_STATE)
    # Act
    line = _notice(root)
    # Assert
    assert ("atami-v2" in line, "peer-reviewed" in line) == (True, False)


def test_the_hosts_version_stands_when_the_article_states_none(tmp_path):
    # Arrange
    root = _bundle(tmp_path, None)
    # Act
    line = _notice(root, {"tag": "v1.2.0"})
    # Assert
    assert "v1.2.0" in line


@pytest.mark.parametrize(
    "state, stated",
    [(None, False), (VERSION_STATE, False), (VERSION_STATE + "stage: draft\n", True), (DRAFT_STATE, True), ("", True)],
)
def test_only_a_file_that_says_so_states_a_stage(tmp_path, state, stated):
    # Arrange
    root = _bundle(tmp_path, state)
    # Act
    found = bundle_module.load(root)
    # Assert
    assert found.stage_stated is stated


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
