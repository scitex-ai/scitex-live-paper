"""Where a project's Live Paper bundle is found, in precedence order."""

from __future__ import annotations

from scitex_live_paper.project_bundle import project_bundle_dir


def _bundle(root, relpath):
    directory = root / relpath
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "claims.json").write_text("{}", encoding="utf-8")
    return directory


def test_writer_published_bundle_is_found(tmp_path):
    # Arrange: SERI and other Writer flows publish under .scitex/writer.
    expected = _bundle(tmp_path, ".scitex/writer/live-paper/bundle")
    # Act
    found = project_bundle_dir(tmp_path)
    # Assert
    assert found == expected


def test_writer_bundle_takes_precedence_over_author_and_built_bundles(tmp_path):
    # Arrange
    expected = _bundle(tmp_path, ".scitex/writer/live-paper/bundle")
    _bundle(tmp_path, "data/live_paper/bundle")
    _bundle(tmp_path, ".scitex/live_paper/bundle")
    _bundle(tmp_path, ".")
    # Act
    found = project_bundle_dir(tmp_path)
    # Assert
    assert found == expected


def test_author_bundle_still_precedes_built_bundle(tmp_path):
    # Arrange
    expected = _bundle(tmp_path, "data/live_paper/bundle")
    _bundle(tmp_path, ".scitex/live_paper/bundle")
    # Act
    found = project_bundle_dir(tmp_path)
    # Assert
    assert found == expected


def test_project_without_claims_has_no_bundle(tmp_path):
    # Arrange: a directory alone, without claims.json, is not a bundle.
    (tmp_path / ".scitex/writer/live-paper/bundle").mkdir(parents=True)
    # Act
    found = project_bundle_dir(tmp_path)
    # Assert
    assert found is None
