"""Records of AI reviews: only named ones, only as safe text (real files, no mocks)."""

from __future__ import annotations

import json

import pytest
from scitex_live_paper._renderer._ai_reviews import (
    FOLDER,
    MAX_RECORD_BYTES,
    MAX_RECORDS,
    MAX_TOTAL_BYTES,
    read_ai_reviews,
    shows_ai_reviews,
    to_html,
)

RECORD = {"file": "round-1.md", "title": "Round 1", "date": "2026-12-24", "model": "Model A"}


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    (root / FOLDER).mkdir(parents=True)
    (root / FOLDER / "round-1.md").write_text("# Verdict\n\nThe *method* is sound.\n")
    (root / FOLDER / "private.md").write_text("not named\n")
    return root


def _name(root, *entries, text=None):
    # JSON is YAML
    settings = root / ".scitex" / "live-paper" / "config.yaml"
    settings.write_text(text if text is not None else json.dumps({"ai_reviews": list(entries)}))


def test_a_folder_of_records_alone_shows_nothing(project):
    # Arrange: records are there, the settings name none.
    # Act
    found = (read_ai_reviews(project), shows_ai_reviews(project))
    # Assert
    assert found == (([], []), False)


def test_only_the_named_record_is_read(project):
    # Arrange
    _name(project, RECORD)
    # Act
    records, problems = read_ai_reviews(project)
    # Assert
    assert ([(r.title, r.date, r.model) for r in records], problems, "not named" in records[0].html) == (
        [("Round 1", "2026-12-24", "Model A")], [], False)


def test_a_day_written_as_a_yaml_date_is_read(project):
    # Arrange
    _name(project, text="ai_reviews:\n  - {file: round-1.md, title: Round 1, date: 2026-12-24, model: Model A}\n")
    # Act
    records, _ = read_ai_reviews(project)
    # Assert
    assert records[0].date == "2026-12-24"


@pytest.mark.parametrize("change", [
    {"file": "../config.md"}, {"file": "sub/round-1.md"}, {"file": "/etc/hosts.md"}, {"file": "round-1.txt"},
    {"file": ".hidden.md"}, {"file": "round\n1.md"}, {"file": "round-1.md\n"}, {"file": "round-1.md\x00"}, {"file": None}, {"file": ""},
    {"title": None}, {"title": " "}, {"title": "a\u202eb"}, {"title": "x" * 201},
    {"date": None}, {"date": "yesterday"}, {"date": 20261224}, {"model": None}, {"model": ""},
])
def test_an_entry_with_a_missing_or_unusable_field_is_not_shown_and_said(project, change):
    # Arrange
    _name(project, {**RECORD, **change})
    # Act
    records, problems = read_ai_reviews(project)
    # Assert
    assert (records, len(problems), shows_ai_reviews(project)) == ([], 1, False)


def test_a_named_record_that_is_absent_is_said_to_the_owner(project):
    # Arrange
    _name(project, {**RECORD, "file": "round-2.md"}, RECORD)
    # Act
    records, problems = read_ai_reviews(project)
    # Assert
    assert (len(records), problems) == (1, [f"Record 1: {FOLDER}/round-2.md is not there."])


def test_a_link_as_a_record_is_not_followed(project, tmp_path):
    # Arrange
    (tmp_path / "secret.md").write_text("secret")
    (project / FOLDER / "link.md").symlink_to(tmp_path / "secret.md")
    _name(project, {**RECORD, "file": "link.md"})
    # Act
    found = (read_ai_reviews(project)[0], shows_ai_reviews(project))
    # Assert
    assert found == ([], False)


def test_a_folder_that_is_a_link_is_not_followed(project, tmp_path):
    # Arrange
    outside = tmp_path / "outside"
    (project / FOLDER).rename(outside)
    (project / FOLDER).symlink_to(outside, target_is_directory=True)
    _name(project, RECORD)
    # Act
    found = (read_ai_reviews(project)[0], shows_ai_reviews(project))
    # Assert
    assert found == ([], False)


@pytest.mark.parametrize(("content", "said"), [
    (b"x" * (MAX_RECORD_BYTES + 1), "is too large"), (b"\xff\xfe\xff", "is not UTF-8 text")])
def test_a_record_that_cannot_be_shown_says_why(project, content, said):
    # Arrange
    (project / FOLDER / "round-1.md").write_bytes(content)
    _name(project, RECORD)
    # Act
    records, problems = read_ai_reviews(project)
    # Assert
    assert (records, said in problems[0], shows_ai_reviews(project)) == ([], True, False)


def test_the_records_together_have_a_limit(project):
    # Arrange
    fitting = MAX_TOTAL_BYTES // MAX_RECORD_BYTES
    (project / FOLDER / "round-1.md").write_bytes(b"x" * MAX_RECORD_BYTES)
    _name(project, *[RECORD] * (fitting + 1))
    # Act
    records, problems = read_ai_reviews(project)
    # Assert
    assert (len(records), len(problems)) == (fitting, 1)


def test_more_records_than_the_limit_are_said(project):
    # Arrange
    _name(project, *[RECORD] * (MAX_RECORDS + 1))
    # Act
    records, problems = read_ai_reviews(project)
    # Assert
    assert (len(records), len(problems)) == (MAX_RECORDS, 1)


@pytest.mark.parametrize("text", ["", "ai_reviews: yes\n", "ai_reviews: {file: round-1.md}\n", "a: [\n"])
def test_settings_without_a_list_show_nothing(project, text):
    # Arrange
    _name(project, text=text)
    # Act
    found = read_ai_reviews(project)
    # Assert
    assert found == ([], [])


@pytest.mark.parametrize("hostile", [
    "<script>alert(1)</script>",
    "text <img src=x onerror=alert(1)> text",
    "<iframe src='https://example.org'></iframe>",
    "[x](javascript:alert(1))",
    "[x](JaVaScRiPt:alert(1))",
    "[x](&#106;avascript:alert(1))",
    "[x](data:text/html;base64,PHNjcmlwdD4=)",
    "[x](vbscript:x)",
    "[x](//example.org/a)",
    "[x](file:///etc/passwd)",
    "[x](../../secret)",
    "<javascript:alert(1)>",
    "[x]: javascript:alert(1)\n\n[x]",
    "![x](https://example.org/pixel.png)",
    "![<b>](data:image/svg+xml,1)",
    "```html\n<script>alert(1)</script>\n```",
    "|a|\n|-|\n|<img src=x onerror=alert(1)>|",
])
def test_hostile_text_becomes_harmless_text(hostile):
    # Arrange
    forbidden = ("<script", "<img", "<iframe", "<a ", "<b>")
    # Act
    html = to_html(hostile)
    # Assert
    assert [tag for tag in forbidden if tag in html] == []


def test_an_attribute_cannot_be_broken_out_of():
    # Arrange
    text = '[x](https://example.org/"onmouseover="alert(1) "t\\" onclick=\\"alert(1)")'
    # Act
    html = to_html(text)
    # Assert
    assert ' onmouseover="' not in html and ' onclick="' not in html


def test_a_web_link_is_kept_and_carries_no_trust():
    # Arrange
    text = "[x](https://example.org/a)"
    # Act
    html = to_html(text)
    # Assert
    assert html == '<p><a href="https://example.org/a" rel="noopener noreferrer nofollow">x</a></p>\n'


def test_headings_stand_below_those_of_the_page():
    # Arrange
    text = "# a\n\n## b\n\n###### c"
    # Act
    html = to_html(text)
    # Assert
    assert html == "<h3>a</h3>\n<h4>b</h4>\n<h6>c</h6>\n"


def test_tables_are_shown_as_tables():
    # Arrange
    text = "|a|b|\n|-|-|\n|1|2|"
    # Act
    html = to_html(text)
    # Assert
    assert "<td>1</td>" in html


def test_a_text_is_rendered_once_for_all_visits():
    # Arrange
    text = "a text no other test renders"
    first, before = to_html(text), to_html.cache_info().hits
    # Act
    second = to_html(text)
    # Assert
    assert (second, to_html.cache_info().hits - before) == (first, 1)
