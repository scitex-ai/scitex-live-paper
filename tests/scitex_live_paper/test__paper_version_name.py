"""``name`` in a ``paper-version/2`` record: how people should read the tag.

It stands in the tag's place only while the paper is exactly on that tag; the tag
stays the identity. A name is somebody else's text: one that is not a short line
is ignored, and markup in it stays text. No mocks: real records, the real renderer.
"""

import shutil
from pathlib import Path

import pytest
import yaml
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._django._ja import localize_page_context
from scitex_live_paper._paper_version import MAX_NAME, PaperVersion, version_context
from scitex_live_paper._renderer.viewer import render_viewer

BUNDLE_MIN = Path(__file__).resolve().parent / "fixtures" / "bundle-min"
TAG, NAME, DAY = "2027-01-city-222089-v1", "2027年1月号 伊東市 v1", "2026-12-23"
RECORD = {"schema": "paper-version/2", "tag": TAG, "date": DAY, "name": NAME}


def _version(**changes) -> PaperVersion:
    return PaperVersion.from_mapping({**RECORD, **changes})


def test_the_name_is_shown_on_the_tag():
    # Arrange
    version = _version()
    # Act
    label = version.label()
    # Assert
    assert label == f"{NAME} · {DAY}"


def test_the_tag_stands_in_the_detail_and_the_exact_label():
    # Arrange
    version = _version()
    # Act
    said = (version.detail(), version.exact())
    # Assert
    assert said == (TAG, f"{TAG} · {DAY}")


@pytest.mark.parametrize("changes", [{"changes": 2}, {"dirty": True}, {"changes": 1, "commit": "a1b2c3d4"}])
def test_a_changed_paper_does_not_carry_the_name(changes):
    # Arrange
    version = _version(**changes)
    # Act
    said = version.label() + version.detail()
    # Assert
    assert NAME not in said


@pytest.mark.parametrize(
    "name",
    [None, "", "   ", 7, ["v1"], "two\nlines", "bell\x07", "turned‮round", "x" * (MAX_NAME + 1)],
)
def test_a_name_that_is_not_a_short_line_is_ignored(name):
    # Arrange
    version = _version(name=name)
    # Act
    label = version.label()
    # Assert
    assert label == f"{TAG} · {DAY}"


def test_a_name_is_trimmed_and_may_be_as_long_as_allowed():
    # Arrange
    name = "x" * MAX_NAME
    # Act
    version = _version(name=f"  {name} ")
    # Assert
    assert version.name == name


def test_the_api_gives_label_tag_and_name():
    # Arrange
    version = _version()
    # Act
    record = version.to_dict()
    # Assert
    assert (record["label"], record["tag"], record["name"]) == (f"{NAME} · {DAY}", TAG, NAME)


def test_a_newer_version_is_told_by_the_tag_alone():
    # Arrange
    same = _version(latest={"label": TAG})
    # Act
    other = _version(latest={"label": NAME})
    # Assert
    assert (same.is_older, other.is_older) == (False, True)


def test_a_name_is_not_translated():
    # Arrange
    from django.utils import translation

    page = version_context(_version(name="Published edition"))
    # Act
    with translation.override("ja"):
        shown = localize_page_context({**page, "stage_notice": page["paper_version_label"]})
    # Assert
    assert (shown["paper_version_label"], shown["stage_notice"]) == (f"Published edition · {DAY}",) * 2


def _page(tmp_path: Path, name: str) -> str:
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    record = {"paper_version": {**RECORD, "name": name}}
    (bundle / "state.yaml").write_text(yaml.safe_dump(record, allow_unicode=True), encoding="utf-8")
    return render_viewer(bundle_module.load(bundle), tmp_path / "site").viewer_html.read_text(encoding="utf-8")


def test_a_page_shows_the_name_and_keeps_the_tag_for_programs_and_the_tooltip(tmp_path):
    # Arrange
    wanted = (
        f"{NAME} · {DAY}</title>",
        f'<meta name="scitex-paper-version" content="{TAG} · {DAY}">',
        f'title="Paper version: {TAG}">{NAME} · {DAY}</span>',
    )
    # Act
    page = _page(tmp_path, NAME)
    # Assert
    assert [text for text in wanted if text not in page] == []


def test_markup_in_a_name_stays_text(tmp_path):
    # Arrange
    name = "<img src=x onerror=alert(1)>"
    # Act
    page = _page(tmp_path, name)
    # Assert
    assert (name in page, "&lt;img src=x onerror=alert(1)&gt;" in page) == (False, True)
