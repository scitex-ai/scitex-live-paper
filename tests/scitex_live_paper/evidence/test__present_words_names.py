"""File names in the sentences shown to readers: no content tag, equal names once (no mocks)."""

from __future__ import annotations

import pytest
from scitex_live_paper.evidence._present_words import file_words, present_words

TAGS = ["4f4314c2", "b2443e76", "cd7929e5", "0a1b2c3d", "ffffffff"]


def _outside(name, tag, **more):
    return {"path": f"<external>/{name} [{tag}]", "role": "source", **more}


def test_the_content_tag_is_not_shown():
    # Arrange
    files = [_outside("endpoint.json", TAGS[0])]
    # Act
    en, ja = file_words(files, named=False)
    # Assert
    assert (en, ja) == ("endpoint.json", "endpoint.json")


def test_one_file_with_a_tag_is_still_named_by_what_it_is():
    # Arrange
    files = [_outside("counts.csv", TAGS[0])]
    # Act
    en, ja = file_words(files)
    # Assert
    assert (en, ja) == ("The source table counts.csv", "元の表 counts.csv")


def test_equal_names_with_other_tags_are_said_once_with_their_count():
    # Arrange
    files = [_outside("endpoint.json", tag) for tag in TAGS]
    # Act
    en, ja = file_words(files, named=False)
    # Assert
    assert (en, ja) == ("endpoint.json (5 files)", "endpoint.json (5 件)")


def test_a_source_and_its_copy_beside_the_paper_are_one_file_to_a_reader():
    # Arrange
    files = [{"path": f"{folder}/jobs.csv", "role": "source"} for folder in ("data", "sources")]
    # Act
    en, ja = file_words(files)
    # Assert
    assert (en, ja) == ("The source table jobs.csv", "元の表 jobs.csv")


def test_and_n_more_counts_the_names_that_differ():
    # Arrange: five names, two of them recorded under several tags
    files = [_outside("endpoint.json", tag) for tag in TAGS]
    files += [_outside("job.json", tag) for tag in TAGS[:2]]
    files += [_outside(name, TAGS[0]) for name in ("a.csv", "b.csv", "c.csv")]
    # Act
    en, ja = file_words(files, named=False)
    # Assert
    assert (en, ja) == (
        "endpoint.json (5 files), job.json (2 files), a.csv and 2 more",
        "endpoint.json (5 件)、job.json (2 件)、a.csv ほか 2 件",
    )


def test_the_first_time_a_name_is_met_decides_its_place():
    # Arrange
    files = [_outside("b.json", TAGS[0]), _outside("a.json", TAGS[1]), _outside("b.json", TAGS[2])]
    # Act
    en, _ = file_words(files, named=False)
    # Assert
    assert en == "b.json (2 files), a.json"


@pytest.mark.parametrize(
    "path, shown",
    [
        ("data/plain.csv", "plain.csv"),
        ("data/notes [20261225]", "notes [20261225]"),  # in the project: part of the name
        ("<external>/notes [2024]", "notes [2024]"),  # too short for a tag
        ("data/notes [draft].txt", "notes [draft].txt"),  # not hex: part of the name
        ("data/run [4f4314c2].csv", "run [4f4314c2].csv"),  # not at the end: part of the name
        ("data/list[0]", "list[0]"),  # too short for a tag
        ("[4f4314c2]", "[4f4314c2]"),  # nothing else to show
    ],
)
def test_a_name_that_carries_no_tag_is_shown_as_it_is(path, shown):
    # Arrange
    files = [{"path": path, "role": "source"}]
    # Act
    en, ja = file_words(files, named=False)
    # Assert
    assert (en, ja) == (shown, shown)


def _kept_back():
    kept = [
        _outside("endpoint.json", tag, state="missing", reason="not_published", why="Site policy.")
        for tag in TAGS
    ]
    return {"state": "as_recorded", "as_of": "2026-12-25", "files": kept}


def test_the_sentence_on_files_kept_back_shows_no_tag():
    # Arrange
    present = _kept_back()
    # Act
    say = present_words(present, "number")
    # Assert
    assert "[" not in say["en"].split("The author's reason")[0]


def test_the_sentence_on_files_kept_back_says_an_equal_name_once():
    # Arrange
    present = _kept_back()
    # Act
    say = present_words(present, "number")
    # Assert
    assert "endpoint.json, endpoint.json" not in say["en"]


def test_the_sentence_on_files_kept_back_counts_no_equal_name_as_more():
    # Arrange
    present = _kept_back()
    # Act
    say = present_words(present, "number")
    # Assert
    assert " more " not in say["en"]


def test_the_sentence_on_files_kept_back_starts_with_the_day_and_the_name():
    # Arrange
    present = _kept_back()
    # Act
    say = present_words(present, "number")
    # Assert
    assert say["en"].startswith("As of the record of 2026-12-25. endpoint.json (5 files) are not published")


def test_the_japanese_sentence_on_files_kept_back_names_the_file_once():
    # Arrange
    present = _kept_back()
    # Act
    say = present_words(present, "number")
    # Assert
    assert "endpoint.json (5 件) は公開していない" in say["ja"]


def test_the_sentence_on_files_outside_the_project_shows_no_tag():
    # Arrange
    spoken = [_outside("endpoint.json", tag, state="missing", reason="external") for tag in TAGS[:2]]
    present = {"state": "not_checked", "reason": "external", "files": spoken}
    # Act
    say = present_words(present, "number")
    # Assert
    assert (say["en"], say["ja"]) == (
        "endpoint.json (2 files) lie outside the project, so this was not checked.",
        "endpoint.json (2 件) がプロジェクトの外にあるため、確認していません。",
    )
