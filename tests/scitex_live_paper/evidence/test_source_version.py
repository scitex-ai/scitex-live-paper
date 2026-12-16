"""The bundle's source-version.json is read for the header (real files, no mocks)."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from scitex_live_paper.evidence.source_version import read_source_version

RECORD = {
    "schema": "scitex-clew.source-version", "schema_version": "1.0.0", "vcs": "git",
    "commit": "abc1234def5678", "short": "abc1234", "committed_at": "2026-12-17T01:38:00+09:00",
    "branch": "main", "dirty": False, "uncommitted_sources": [],
    "repository_url": "https://git.example/p", "commit_url": "https://git.example/p/commit/abc1234",
    "history_url": "https://git.example/p/commits/abc1234",
    "summary": {"ja": "この記事は 2026-12-17 版（コミット abc1234、2026-12-17 01:38）の資料から作成",
                "en": "This article was built from the 2026-12-17 version of the sources (commit abc1234, 2026-12-17 01:38)."},
}


def test_the_shown_part_of_the_record_is_read(tmp_path):
    # Arrange
    (tmp_path / "source-version.json").write_text(json.dumps(RECORD, ensure_ascii=False))
    # Act
    shown = read_source_version(tmp_path)
    # Assert
    assert shown == {"summary": RECORD["summary"], "short": "abc1234", "commit": "abc1234def5678",
                     "committed_at": "2026-12-17T01:38:00+09:00", "dirty": False,
                     "commit_url": RECORD["commit_url"], "history_url": RECORD["history_url"]}


def test_links_that_are_not_web_addresses_are_dropped(tmp_path):
    # Arrange
    record = {**RECORD, "commit_url": "javascript:alert(1)", "history_url": "file:///etc/passwd",
              "uncommitted_sources": ["data/a.csv"]}
    (tmp_path / "source-version.json").write_text(json.dumps(record))
    # Act
    shown = read_source_version(tmp_path)
    # Assert
    assert (shown["commit_url"], shown["history_url"], shown["dirty"]) == (None, None, True)


def test_an_absent_record_shows_nothing(tmp_path):
    # Arrange: a bundle without source-version.json.
    bundle = tmp_path
    # Act
    shown = read_source_version(bundle)
    # Assert
    assert shown is None


@pytest.mark.parametrize("content", ["not json", "[]", "{}"])
def test_an_unusable_record_shows_nothing(tmp_path, content):
    # Arrange
    (tmp_path / "source-version.json").write_text(content)
    # Act
    shown = read_source_version(tmp_path)
    # Assert
    assert shown is None


GIT = shutil.which("git")


@pytest.mark.skipif(GIT is None, reason="git is not installed")
def test_clews_own_record_from_a_git_project_is_read(tmp_path):
    # Arrange: scitex-clew develop (git provenance, #394) in a real repository.
    writer = pytest.importorskip("scitex_clew._evidence_provider._live_paper_source_version")
    git = GIT
    project = tmp_path / "project"
    (project / "data").mkdir(parents=True)
    (project / "data" / "a.csv").write_text("x\n1\n")
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org", "PATH": "/usr/bin:/bin"}
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "data"]):
        subprocess.run([git, "-C", str(project), *args], check=True, env=env, capture_output=True)
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    # Act
    written = writer.write_source_version(bundle, project, [{"source_file": "data/a.csv"}],
                                          "https://git.example/p")
    shown = read_source_version(bundle)
    # Assert
    assert (written is not None, shown["short"] == written["short"],
            shown["summary"]["ja"].startswith("この記事は"), shown["history_url"] is not None) == (
        True, True, True, True)
