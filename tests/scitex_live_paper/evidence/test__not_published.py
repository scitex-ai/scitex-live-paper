"""Files the author keeps out of the published project: said with the reason, never green (no mocks)."""

from __future__ import annotations

import json

import pytest
from scitex_live_paper.evidence._not_published import MAX_REASON, read_not_published, reason_for

from test__present import RESULT, SCRIPT, TABLE, check, make_paper, states

WHY = "It names other users of the machine."


@pytest.fixture
def paper(tmp_path):
    return make_paper(tmp_path)


def _list(project, *entries, text=None):
    folder = project / ".scitex" / "live-paper"
    folder.mkdir(parents=True, exist_ok=True)
    # JSON is YAML
    (folder / "config.yaml").write_text(text if text is not None else json.dumps({"not_published": list(entries)}))


def _present(project, **options):
    return check(project, **options)["claims"][2]["present"]


@pytest.mark.parametrize("listed", [TABLE, "scripts/make_out", "scripts/make_out/", "./scripts/make_out"])
def test_an_absent_listed_file_leaves_the_record_standing_with_the_reason(paper, listed):
    # Arrange
    (paper / TABLE).unlink()
    _list(paper, {"path": listed, "reason": WHY})
    # Act
    present = _present(paper)
    # Assert
    assert (present["state"], present["group"], present["say"]["en"]) == (
        "as_recorded",
        "recorded",
        "As of the record of 2026-12-20. seedlings.csv is not published, so it was not checked again now."
        f" The author's reason: {WHY}",
    )


def test_the_sentence_on_the_number_says_it_too_in_japanese(paper):
    # Arrange
    (paper / TABLE).unlink()
    _list(paper, {"path": TABLE, "reason": "他の利用者の名前を含む"})
    # Act
    present = check(paper)["claims"][3]["present"]
    # Assert
    assert present["say"]["ja"] == (
        "2026-12-20 の記録のとおりです。seedlings.csv は公開していないため、いまは確認していません。"
        "著者の理由：他の利用者の名前を含む"
    )


def test_every_number_on_a_listed_file_carries_the_mark_that_is_counted(paper):
    # Arrange: one file listed, another one changed; the mark does not depend on the state.
    (paper / TABLE).unlink()
    (paper / SCRIPT).write_text("print(1)\n")
    _list(paper, {"path": TABLE, "reason": WHY})
    # Act
    claims = check(paper)["claims"]
    # Assert
    assert [c["present"].get("not_published") for c in claims] == [None, None, True, True]


@pytest.mark.parametrize("path", [".", "./", "/", "", " "])
def test_an_entry_for_the_whole_project_has_no_effect(paper, path):
    # Arrange
    (paper / TABLE).unlink()
    _list(paper, {"path": path, "reason": WHY})
    # Act
    found = (read_not_published([paper]), _present(paper)["state"])
    # Assert
    assert found == ({}, "not_checked")


def test_an_absent_file_that_is_not_listed_is_not_checked(paper):
    # Arrange
    (paper / TABLE).unlink()
    _list(paper, {"path": RESULT, "reason": WHY})
    # Act
    present = _present(paper)
    # Assert
    assert (present["state"], present["reason"]) == ("not_checked", "missing")


def test_one_listed_and_one_missing_file_are_not_checked(paper):
    # Arrange
    (paper / TABLE).unlink()
    (paper / SCRIPT).unlink()
    _list(paper, {"path": TABLE, "reason": WHY})
    # Act
    present = _present(paper)
    # Assert
    assert (present["state"], present["reason"]) == ("not_checked", "missing")


def test_a_listed_file_that_is_there_is_compared(paper):
    # Arrange
    _list(paper, {"path": TABLE, "reason": WHY})
    # Act
    same = states(check(paper))["DIFF"]
    (paper / TABLE).write_text("other\n")
    # Assert
    assert (same, states(check(paper))["DIFF"]) == ("unchanged", "changed")


def test_a_changed_file_outweighs_a_listed_one(paper):
    # Arrange
    (paper / TABLE).unlink()
    (paper / SCRIPT).write_text("print(1)\n")
    _list(paper, {"path": TABLE, "reason": WHY})
    # Act
    found = states(check(paper))["DIFF"]
    # Assert
    assert found == "changed"


def test_an_absent_listed_result_file_is_unchecked_and_breaks_no_chain(paper):
    # Arrange
    (paper / RESULT).unlink()
    _list(paper, {"path": RESULT, "reason": WHY})
    # Act
    status = check(paper)
    claim = status["claims"][2]
    # Assert
    assert (claim["status"], claim["checked"], WHY in claim["reason"], status["chain"]) == (
        "unchecked",
        "unavailable",
        True,
        "intact",
    )


def test_the_list_is_read_without_a_project_too(paper):
    # Arrange
    (paper / TABLE).unlink()
    _list(paper, {"path": TABLE, "reason": WHY})
    # Act
    present = _present(paper, alone=True)
    # Assert
    assert WHY in present["say"]["en"]


@pytest.mark.parametrize(
    "entry",
    [
        TABLE,
        {"path": TABLE},
        {"path": TABLE, "reason": "  "},
        {"path": TABLE, "reason": "x" * (MAX_REASON + 1)},
        {"path": "", "reason": WHY},
        {"path": ".", "reason": WHY},
        {"path": "/", "reason": WHY},
        {"path": "scripts/../scripts", "reason": WHY},
        {"path": 7, "reason": WHY},
    ],
)
def test_an_entry_that_says_too_little_counts_for_nothing(paper, entry):
    # Arrange
    (paper / TABLE).unlink()
    _list(paper, entry)
    # Act
    present = _present(paper)
    # Assert
    assert present["state"] == "not_checked"


@pytest.mark.parametrize("text", ["", "theme: dark\n", "not_published: all\n", "[1, 2]\n", "a: [\n", "\x00"])
def test_settings_without_a_usable_list_list_nothing(paper, text):
    # Arrange
    _list(paper, text=text)
    # Act
    found = read_not_published([paper])
    # Assert
    assert found == {}


def test_settings_reached_through_a_link_are_not_followed_out_of_the_project(paper, tmp_path):
    # Arrange
    outside = tmp_path / "outside.yaml"
    outside.write_text(json.dumps({"not_published": [{"path": TABLE, "reason": WHY}]}))
    folder = paper / ".scitex" / "live-paper"
    folder.mkdir(parents=True)
    (folder / "config.yaml").symlink_to(outside)
    # Act
    found = read_not_published([paper])
    # Assert
    assert found == {}


def test_the_nearest_entry_gives_the_reason():
    # Arrange
    listed = {"data": "all", "data/raw": "raw"}
    # Act
    found = [reason_for(p, listed) for p in ("data/raw/a", "data/b", "database/c", "data/../x")]
    # Assert
    assert found == ["raw", "all", None, None]
