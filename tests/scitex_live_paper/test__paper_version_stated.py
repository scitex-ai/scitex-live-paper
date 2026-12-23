"""A bundle that states its own version in full, beside what its host knows of the project.

The version line stands beside this bundle's PDF, so the bundle names it. What
only the host can know stays: that a newer version exists, that the project moved on.
"""

from __future__ import annotations

import pytest

from scitex_live_paper import PaperVersion
from scitex_live_paper._paper_version import resolve_paper_version
from scitex_live_paper._types import PaperState

STATED = {"schema": "paper-version/2", "tag": "v2", "tags": [{"name": "v2", "date": "2026-12-23T05:00:00+09:00"}]}
NEWEST_FIRST = [
    {"name": "v3", "date": "2026-12-24"},
    {"name": "v2", "date": "2026-12-23"},
    {"name": "v1", "date": "2026-12-01"},
]
LINE = "v2 · 2026-12-23"
MOVED = "The project has changed since this version."


def _shown(host, **state):
    """(label, detail, whether a newer version is announced) of the line every page shows."""
    record = {"schema": "paper-version/2", **host} if host is not None else None
    version = resolve_paper_version(record, PaperState(**state))
    return version.label(), version.detail(), version.is_older


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        pytest.param({"tag": None, "changes": 40, "commit": "a1b2c3d4"}, (LINE, "Stated by the author.", False), id="host-without-tags"),
        pytest.param({"tag": "v2", "tags": NEWEST_FIRST[1:]}, (LINE, "", False), id="host-on-the-same-tag"),
        pytest.param({"tag": "v2", "changes": 3, "tags": NEWEST_FIRST[1:]}, (LINE, MOVED, False), id="three-changes-later"),
        pytest.param({"tag": "v3", "tags": NEWEST_FIRST, "latest": {"label": "v3", "url": "/v3/"}}, (LINE, MOVED, True), id="host-names-a-newer-one"),
        pytest.param({"tag": "v3", "tags": NEWEST_FIRST}, (LINE, MOVED, True), id="newer-one-only-in-the-tags"),
        pytest.param({"tag": "v1", "tags": NEWEST_FIRST[2:]}, (LINE, "Stated by the author; not found in the project's tags.", False), id="tag-unknown-to-the-host"),
        pytest.param({"tag": "v1", "tags": [NEWEST_FIRST[0], NEWEST_FIRST[2]], "latest": {"label": "v3", "url": "/v3/"}}, (LINE, "Stated by the author; not found in the project's tags.", False), id="newer-one-of-something-else"),
        pytest.param({"tag": None, "latest": {"label": "v3", "url": "/v3/"}}, (LINE, "Stated by the author.", False), id="newer-one-without-tags"),
        pytest.param(None, (LINE, "", False), id="no-host"),
    ],
)
def test_the_paper_names_its_own_version_and_the_host_what_came_after(host, expected):
    # Arrange
    paper = PaperVersion.from_mapping(STATED)
    # Act
    shown = _shown(host, paper_version=paper)
    # Assert
    assert shown == expected


def test_the_short_version_field_stays_behind_the_host():
    # Arrange
    host = {"tag": None, "commit": "a1b2c3d4", "date": "2026-12-20"}
    # Act
    label, _, _ = _shown(host, version="paper-v0.1", built_at="2026-12-01")
    # Assert
    assert label == "draft a1b2c3d · 2026-12-20"


def test_tags_that_are_about_something_else_are_not_listed():
    # Arrange
    stated = PaperVersion.from_mapping({"schema": "paper-version/2", "tag": "city-v2"})
    host = {"schema": "paper-version/2", "tag": "v3", "tags": NEWEST_FIRST}
    # Act
    version = resolve_paper_version(host, PaperState(paper_version=stated))
    # Assert
    assert [ref.name for ref in version.tags] == [ref.name for ref in stated.tags]
