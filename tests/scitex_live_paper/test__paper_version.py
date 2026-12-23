"""The paper's version line from a ``paper-version/1`` record (no commit, no date).

Like ``git describe --tags``: on a tag, the tag; after it, the tag plus the
number of changes; no tag, work in progress. Any tag name is shown as written,
never interpreted.
"""

from __future__ import annotations

from scitex_live_paper import PaperVersion


def _record(**fields):
    return {"schema": "paper-version/1", **fields}


def _refused(record) -> bool:
    """Whether the contract refuses *record* (ValueError)."""
    try:
        PaperVersion.from_mapping(record)
    except ValueError:
        return True
    return False


def test_on_a_tag_the_label_is_the_tag():
    # Arrange
    version = PaperVersion.from_mapping(_record(tag="v1.2.0", changes=0))
    # Act
    label = version.label()
    # Assert
    assert label == "v1.2.0"


def test_after_a_tag_the_label_counts_the_changes():
    # Arrange
    version = PaperVersion.from_mapping(_record(tag="v1.2.0", changes=3))
    # Act
    label = version.label()
    # Assert
    assert label == "v1.2.0 + 3 changes (work in progress)"


def test_one_change_after_a_tag_is_singular():
    # Arrange
    version = PaperVersion.from_mapping(_record(tag="v1.2.0", changes=1))
    # Act
    label = version.label()
    # Assert
    assert label == "v1.2.0 + 1 change (work in progress)"


def test_without_a_tag_the_paper_is_work_in_progress():
    # Arrange
    version = PaperVersion.from_mapping(_record(tag=None, changes=12))
    # Act
    label = version.label()
    # Assert
    assert label == "Work in progress (no version tag)"


def test_any_tag_name_is_shown_as_written():
    # Arrange: not semver, and MAJOR means nothing special.
    version = PaperVersion.from_mapping(_record(tag="submitted-to-elife", changes=0))
    # Act
    label = version.label()
    # Assert
    assert label == "submitted-to-elife"


def test_a_pre_release_tag_is_shown_exactly_as_written():
    # Arrange: any format: v1.2.3-alpha, v1.2.9a ...
    version = PaperVersion.from_mapping(_record(tag="v1.2.3-alpha", changes=2))
    # Act
    label = version.label()
    # Assert
    assert label == "v1.2.3-alpha + 2 changes (work in progress)"


def test_a_record_of_another_schema_is_refused():
    # Arrange
    record = {"schema": "paper-version/99", "tag": "v1"}
    # Act
    refused = _refused(record)
    # Assert
    assert refused


def test_a_negative_change_count_is_refused():
    # Arrange
    record = _record(tag="v1", changes=-1)
    # Act
    refused = _refused(record)
    # Assert
    assert refused


def test_the_record_round_trips_with_its_label():
    # Arrange
    record = _record(
        tag="v1.2.0",
        changes=2,
        tags=[{"name": "v1.2.0", "date": "2026-12-01T10:00:00+00:00"}],
    )
    # Act
    out = PaperVersion.from_mapping(record).to_dict()
    # Assert
    assert out == {
        **record,
        "schema": "paper-version/2",
        "label": "v1.2.0 + 2 changes (work in progress)",
        "name": None,
        "commit": None,
        "date": "",
        "dirty": False,
        "latest": None,
    }
