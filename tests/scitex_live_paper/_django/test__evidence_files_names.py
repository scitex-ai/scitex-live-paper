"""Listing a manuscript directory beneath the authorized root follows no link."""

from __future__ import annotations

from scitex_live_paper._django._evidence_files import ResourceError, ResourceReader


def _status(reader, name):
    """The HTTP status the reader refuses *name* with (None when it lists it)."""
    try:
        reader.names(name)
    except ResourceError as error:
        return error.status
    return None


def test_names_lists_only_regular_files_and_no_links(tmp_path):
    # Arrange
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.tex").write_text("x")
    root = tmp_path / "root"
    folder = root / "doc"
    folder.mkdir(parents=True)
    (folder / "b.tex").write_text("b")
    (folder / "a.tex").write_text("a")
    (folder / "sub").mkdir()
    (folder / "link.tex").symlink_to(outside / "secret.tex")
    # Act
    with ResourceReader(root) as reader:
        names = reader.names("doc")
    # Assert
    assert names == ["a.tex", "b.tex"]


def test_names_refuses_a_linked_directory_and_leaving_the_root(tmp_path):
    # Arrange
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "root"
    root.mkdir()
    (root / "linked").symlink_to(outside)
    # Act
    with ResourceReader(root) as reader:
        statuses = [_status(reader, n) for n in ("linked", "../outside", "missing")]
    # Assert
    assert statuses == [403, 403, 404]
