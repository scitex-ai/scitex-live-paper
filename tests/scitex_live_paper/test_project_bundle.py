"""Apps hand bundles to Live Paper; the reader finds them (real files, no mocks)."""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import scitex_live_paper
from scitex_live_paper.project_bundle import (
    LEGACY_WRITER_BUNDLE,
    REGISTRY_RELPATH,
    project_bundle_dir,
    register_bundle,
    registered_bundles,
    unregister_bundle,
)


def make_bundle(root: Path, relative: str) -> Path:
    bundle = root / relative
    bundle.mkdir(parents=True)
    (bundle / "claims.json").write_text("[]")
    return bundle


def test_a_registered_bundle_is_the_projects_bundle(tmp_path):
    # Arrange: an author bundle exists, and an app registers its own.
    make_bundle(tmp_path, "data/live_paper/bundle")
    built = make_bundle(tmp_path, "articles/2026-10/v1")
    # Act
    entry = scitex_live_paper.register_bundle(
        tmp_path, built, app="seri", live_url="/apps/seri/live/", rebuild_url="/apps/seri/rebuild/")
    # Assert
    assert (project_bundle_dir(tmp_path), entry.path, entry.app, entry.live_url,
            (tmp_path / REGISTRY_RELPATH).is_file()) == (
        built, "articles/2026-10/v1", "seri", "/apps/seri/live/", True)


def test_the_most_recent_registration_comes_first(tmp_path):
    # Arrange
    first = make_bundle(tmp_path, "articles/v1")
    second = make_bundle(tmp_path, "articles/v2")
    register_bundle(tmp_path, first, app="seri")
    register_bundle(tmp_path, second, app="seri")
    # Act: registering v1 again makes it the newest.
    register_bundle(tmp_path, "articles/v1", app="seri")
    # Assert
    assert [b.path for b in registered_bundles(tmp_path)] == ["articles/v1", "articles/v2"]


def _refusal(project: Path, bundle: Path) -> str:
    try:
        register_bundle(project, bundle, app="seri")
    except ValueError as error:
        return str(error)
    return "accepted"


def test_a_bundle_outside_the_project_or_without_claims_is_refused(tmp_path):
    # Arrange
    project = tmp_path / "project"
    project.mkdir()
    outside = make_bundle(tmp_path, "elsewhere")
    empty = project / "empty"
    empty.mkdir()
    # Act
    refusals = [_refusal(project, outside), _refusal(project, empty)]
    # Assert
    assert (["not inside" in refusals[0], "no claims.json" in refusals[1]],
            registered_bundles(project)) == ([True, True], [])


def test_unregistering_falls_back_to_the_folder_rule(tmp_path):
    # Arrange
    author = make_bundle(tmp_path, "data/live_paper/bundle")
    built = make_bundle(tmp_path, "articles/v1")
    register_bundle(tmp_path, built, app="seri")
    # Act
    removed = unregister_bundle(tmp_path, built)
    # Assert
    assert (removed, project_bundle_dir(tmp_path), unregister_bundle(tmp_path, built)) == (
        True, author, False)


def test_a_registered_bundle_that_lost_its_claims_is_skipped(tmp_path):
    # Arrange
    author = make_bundle(tmp_path, "data/live_paper/bundle")
    built = make_bundle(tmp_path, "articles/v1")
    register_bundle(tmp_path, built, app="seri")
    (built / "claims.json").unlink()
    # Act
    found = project_bundle_dir(tmp_path)
    # Assert
    assert found == author


def test_the_shared_writer_folder_still_opens_but_is_deprecated(tmp_path):
    # Arrange: the 2026-12-16 hot-patch location, beside an author bundle.
    make_bundle(tmp_path, "data/live_paper/bundle")
    legacy = make_bundle(tmp_path, LEGACY_WRITER_BUNDLE)
    # Act
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        found = project_bundle_dir(tmp_path)
    # Assert
    assert (found, [w.category for w in caught]) == (legacy, [DeprecationWarning])


def test_a_corrupt_registry_means_nothing_registered(tmp_path):
    # Arrange
    author = make_bundle(tmp_path, "data/live_paper/bundle")
    registry = tmp_path / REGISTRY_RELPATH
    registry.parent.mkdir(parents=True)
    registry.write_text("{not json")
    # Act
    found = (registered_bundles(tmp_path), project_bundle_dir(tmp_path))
    # Assert
    assert found == ([], author)


def test_the_registry_file_names_its_schema(tmp_path):
    # Arrange
    register_bundle(tmp_path, make_bundle(tmp_path, "a"), app="writer", label="Draft")
    # Act
    data = json.loads((tmp_path / REGISTRY_RELPATH).read_text())
    # Assert
    assert (data["schema"], data["bundles"][0]["label"]) == (
        "scitex-live-paper.bundle-registry/v1", "Draft")
