"""The server-composed version and stage lines read in plain Japanese (no mocks)."""

from __future__ import annotations

import pytest
from django.utils import translation

from scitex_live_paper._django._ja import localize_page_context, version_text


@pytest.mark.parametrize(
    ("english", "japanese"),
    [
        ("Work in progress (no version tag)", "作成中の版（版番号はまだありません）"),
        ("Work in progress (no version tag) · 2026-12-16", "作成中の版（版番号はまだありません） · 2026-12-16"),
        ("v1.2.0 + 3 changes (work in progress)", "v1.2.0 から 3 件の変更（作成中）"),
        ("v1.2.0 + 1 change (work in progress) · 2026-12-16", "v1.2.0 から 1 件の変更（作成中） · 2026-12-16"),
        ("draft abc1234 (uncommitted edits)", "下書き abc1234 （保存前の変更あり）"),
        ("Work in progress · Not peer-reviewed · v3", "作成中 · 査読前 · v3"),
        ("3 changes after v1.2.0", "v1.2.0 の後に 3 件の変更"),
        ("version unknown", "版は不明"),
        ("v1.2.0", "v1.2.0"),
    ],
)
def test_a_version_line_reads_in_japanese(english, japanese):
    # Arrange
    line = english
    # Act
    found = version_text(line)
    # Assert
    assert found == japanese


def test_the_page_lines_follow_the_active_language():
    # Arrange
    page = {"stage_notice": "Work in progress", "paper_version_label": "Work in progress (no version tag)",
            "paper_version_detail": "no version tag yet", "app_label": "SciTeX Live Paper"}
    # Act
    with translation.override("ja"):
        japanese = localize_page_context(page)
    with translation.override("en"):
        english = localize_page_context(page)
    # Assert
    assert (japanese, english) == (
        {"stage_notice": "作成中", "paper_version_label": "作成中の版（版番号はまだありません）",
         "paper_version_detail": "版番号はまだありません", "app_label": "SciTeX Live Paper",
         "reader_lang": "ja", "shell_lang": "ja"},
        {**page, "reader_lang": "en", "shell_lang": "en"},
    )


def test_a_versions_own_name_is_not_translated():
    # Arrange
    from scitex_live_paper._paper_version import PaperVersion, version_context

    record = {"schema": "paper-version/2", "tag": "v1", "date": "2026-12-23", "name": "Published edition"}
    page = version_context(PaperVersion.from_mapping(record))
    # Act
    with translation.override("ja"):
        shown = localize_page_context({**page, "stage_notice": page["paper_version_label"]})
    # Assert
    assert (shown["paper_version_label"], shown["stage_notice"]) == ("Published edition · 2026-12-23",) * 2
