"""The author's settings: what cannot be read is no setting, and never an error (real files, no mocks)."""

from __future__ import annotations

import pytest
from scitex_live_paper.evidence._project_config import CONFIG, read_config, read_list


def _settings(root, content: bytes):
    path = root / CONFIG
    path.parent.mkdir(parents=True)
    path.write_bytes(content)


@pytest.mark.parametrize("content", [
    b"", b"a: [\n", b"- a\n", b"\xff\xfe\xff", b"[" * 50_000, b"a: !!python/object/apply:os.getcwd []\n"])
def test_settings_that_cannot_be_read_are_no_settings(tmp_path, content):
    # Arrange
    _settings(tmp_path, content)
    # Act
    config = read_config(tmp_path)
    # Assert
    assert config == {}


def test_no_settings_file_is_no_settings(tmp_path):
    # Arrange: a project without the file.
    # Act
    config = read_config(tmp_path)
    # Assert
    assert config == {}


def test_a_list_is_read_and_anything_else_is_none(tmp_path):
    # Arrange
    _settings(tmp_path, b"listed: [a, b]\nword: a\n")
    # Act
    found = [read_list(tmp_path, key) for key in ("listed", "word", "absent")]
    # Assert
    assert found == [["a", "b"], [], []]
