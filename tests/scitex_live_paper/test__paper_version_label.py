"""The paper's one version line, ``<tag or short commit> · <YYYY-MM-DD>`` (``paper-version/2``).

A reader or reviewer must be able to say which version they read: a tagged
state reads as its tag and date, an untagged or edited state says "draft"
with its commit, and when nothing records the version every surface says
"version unknown" instead of inventing one.
"""

from __future__ import annotations

import pytest
from scitex_live_paper import PaperState, PaperVersion
from scitex_live_paper._paper_version import (
    UNKNOWN_LABEL,
    resolve_paper_version,
    version_context,
    version_label,
)

COMMIT = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"


def _record(**fields):
    return {"schema": "paper-version/2", **fields}


def _label(**fields) -> str:
    return PaperVersion.from_mapping(_record(**fields)).label()


def test_a_tagged_commit_reads_as_its_tag_and_date():
    # Arrange
    fields = {
        "tag": "v1.2.0",
        "changes": 0,
        "commit": COMMIT,
        "date": "2026-12-01T10:00:00+09:00",
    }
    # Act
    label = _label(**fields)
    # Assert
    assert label == "v1.2.0 · 2026-12-01"


def test_an_untagged_commit_reads_as_a_draft_with_its_short_commit():
    # Arrange
    fields = {
        "tag": None,
        "changes": 5,
        "commit": COMMIT,
        "date": "2026-12-14T09:00:00Z",
    }
    # Act
    label = _label(**fields)
    # Assert
    assert label == "draft a1b2c3d · 2026-12-14"


def test_a_commit_after_a_tag_is_a_draft_too():
    # Arrange
    fields = {"tag": "v1.2.0", "changes": 3, "commit": COMMIT, "date": "2026-12-14"}
    # Act
    version = PaperVersion.from_mapping(_record(**fields))
    # Assert
    assert (version.label(), version.detail()) == (
        "draft a1b2c3d · 2026-12-14",
        "3 changes after v1.2.0",
    )


def test_a_dirty_tree_says_it_has_uncommitted_edits():
    # Arrange: even on the tag itself, edits make it a draft.
    fields = {
        "tag": "v1.2.0",
        "changes": 0,
        "commit": COMMIT,
        "dirty": True,
        "date": "2026-12-14",
    }
    # Act
    label = _label(**fields)
    # Assert
    assert label == "draft a1b2c3d (uncommitted edits) · 2026-12-14"


def test_without_a_commit_date_a_tag_uses_its_own_date():
    # Arrange
    fields = {
        "tag": "v1.1.0",
        "changes": 0,
        "tags": [
            {"name": "v1.2.0", "date": "2026-12-01T10:00:00+00:00"},
            {"name": "v1.1.0", "date": "2026-11-02T09:00:00+00:00"},
        ],
    }
    # Act
    label = _label(**fields)
    # Assert
    assert label == "v1.1.0 · 2026-11-02"


def test_without_any_date_the_label_has_no_date():
    # Arrange
    fields = {"tag": "submitted", "changes": 0}
    # Act
    label = _label(**fields)
    # Assert
    assert label == "submitted"


def test_a_version_1_record_still_reads():
    # Arrange: an older host's record (no commit, no date).
    record = {"schema": "paper-version/1", "tag": "v1.2.0", "changes": 2}
    # Act
    label = PaperVersion.from_mapping(record).label()
    # Assert
    assert label == "v1.2.0 + 2 changes (work in progress)"


def test_nothing_recorded_reads_as_version_unknown():
    # Arrange
    version = resolve_paper_version(None, PaperState(stage="draft"))
    # Act
    label = version_label(version)
    # Assert
    assert (version, label) == (None, UNKNOWN_LABEL)


def test_the_bundle_state_version_and_build_date_are_the_fallback():
    # Arrange
    state = PaperState(version="paper-v0.3", built_at="2026-12-03T08:00:00")
    # Act
    label = version_label(resolve_paper_version(None, state))
    # Assert
    assert label == "paper-v0.3 · 2026-12-03"


def test_a_build_date_alone_names_no_version():
    # Arrange: a date is not a version; nothing is invented from it.
    state = PaperState(built_at="2026-12-03")
    # Act
    label = version_label(resolve_paper_version(None, state))
    # Assert
    assert label == UNKNOWN_LABEL


def test_the_host_record_wins_over_the_bundle():
    # Arrange
    state = PaperState(version="paper-v0.3")
    host = _record(tag="v2.0.0", changes=0, commit=COMMIT, date="2026-12-10")
    # Act
    label = version_label(resolve_paper_version(host, state))
    # Assert
    assert label == "v2.0.0 · 2026-12-10"


def test_a_state_yaml_record_wins_over_its_version_label():
    # Arrange
    record = PaperVersion.from_mapping(
        _record(tag=None, commit=COMMIT, date="2026-12-11")
    )
    state = PaperState(version="paper-v0.3", paper_version=record)
    # Act
    label = version_label(resolve_paper_version(None, state))
    # Assert
    assert label == "draft a1b2c3d · 2026-12-11"


def test_an_older_version_names_the_latest():
    # Arrange
    record = _record(
        tag="v1.1.0",
        changes=0,
        latest={"label": "v1.2.0", "url": "/p/x?version=v1.2.0"},
    )
    # Act
    latest = version_context(PaperVersion.from_mapping(record))["paper_version_latest"]
    # Assert
    assert (latest.label, latest.url) == ("v1.2.0", "/p/x?version=v1.2.0")


def test_the_latest_version_is_not_called_older():
    # Arrange: a host may always send "latest"; on it, nothing is older.
    record = _record(tag="v1.2.0", changes=0, latest={"label": "v1.2.0"})
    # Act
    latest = version_context(PaperVersion.from_mapping(record))["paper_version_latest"]
    # Assert
    assert latest is None


@pytest.mark.parametrize(
    "fields",
    [
        {"commit": "not-hex!"},
        {"commit": "abc"},
        {"dirty": "yes"},
        {"date": ["2026-12-14"]},
        {"latest": {"url": "/x"}},
        {"latest": {"label": "v2", "url": "javascript:alert(1)"}},
        {"latest": {"label": "v2", "url": "//evil.example/x"}},
    ],
)
def test_a_malformed_version_2_field_is_refused(fields):
    # Arrange
    record = _record(tag="v1", **fields)
    # Act
    try:
        PaperVersion.from_mapping(record)
        refused = False
    except ValueError:
        refused = True
    # Assert
    assert refused


def test_the_record_round_trips_with_its_label():
    # Arrange
    record = _record(tag=None, changes=4, commit=COMMIT, date="2026-12-14", dirty=True)
    # Act
    out = PaperVersion.from_mapping(record).to_dict()
    # Assert
    assert (out["schema"], out["label"], out["commit"], out["dirty"]) == (
        "paper-version/2",
        "draft a1b2c3d (uncommitted edits) · 2026-12-14",
        COMMIT,
        True,
    )
