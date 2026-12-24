"""What the reader's download button offers, through a real mounted host (no mocks).

The paper PDF, the one-file reader (HTML with claims) and the evidence bundle
(.zip) are named ``<project>_<date>_<commit>.<ext>`` from the host's record of
the paper's version (``wip`` and today without one); the zip holds the
bundle's files under one folder, the supplement and its sidecars included
when the paper has one; the one-file reader is rendered once per paper
version and evidence, then served from the cache; access is the reader's own.
"""

from __future__ import annotations

import dataclasses
import io
import os
import shutil
import tempfile
import zipfile
from datetime import UTC, datetime

import pytest

from ..._two_pdf_bundle import write_two_pdf_bundle
from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture

RECORD = {
    "schema": "paper-version/2",
    "tag": "v1.1.0",
    "changes": 0,
    "commit": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    "date": "2026-12-01T10:00:00+09:00",
}
TODAY = f"{datetime.now(UTC):%Y-%m-%d}"


def _with_version(host):
    host.contexts["alice"] = dataclasses.replace(
        host.contexts["alice"], paper_version=RECORD
    )


def _with_supplement(host):
    root = host.roots["alice"]
    for stale in ("pdf-anchors.json", "manuscript.pdf-anchors.json"):
        (root / stale).unlink(missing_ok=True)
    built = write_two_pdf_bundle(root.parent / "two-pdf")
    for item in built.iterdir():
        shutil.copyfile(item, root / item.name)


def _disposition(response):
    return response["Content-Disposition"]


def test_downloads_are_named_after_the_project_date_and_commit(evidence_host):
    # Arrange
    _with_version(evidence_host)
    # Act
    names = [
        _disposition(get(evidence_host, "api/pdf", download="1")),
        _disposition(get(evidence_host, "single-file.html")),
        _disposition(get(evidence_host, "bundle.zip")),
    ]
    # Assert
    assert names == [
        'attachment; filename="alice_2026-12-01_a1b2c3d.pdf"',
        'attachment; filename="alice_2026-12-01_a1b2c3d.html"',
        'attachment; filename="alice_2026-12-01_a1b2c3d.zip"',
    ]


def test_without_a_recorded_version_a_download_is_named_today_and_wip(evidence_host):
    # Arrange
    # Act
    name = _disposition(get(evidence_host, "bundle.zip"))
    # Assert
    assert name == f'attachment; filename="alice_{TODAY}_wip.zip"'


def test_the_evidence_bundle_holds_the_papers_files_and_its_supplement(evidence_host):
    # Arrange
    _with_supplement(evidence_host)
    # Act
    response = get(evidence_host, "bundle.zip")
    body = b"".join(response.streaming_content)
    names = zipfile.ZipFile(io.BytesIO(body)).namelist()
    folder = f"alice_{TODAY}_wip/"
    # Assert: one folder; the PDFs, the supplement's sidecars and the claims.
    assert (
        response.status_code,
        response["Content-Type"],
        all(name.startswith(folder) for name in names),
        {
            folder + "manuscript.pdf",
            folder + "supplementary.pdf",
            folder + "supplementary.pdf-anchors.json",
            folder + "claims.json",
        }
        <= set(names),
    ) == (200, "application/zip", True, True), names


def test_the_evidence_bundle_opens_with_the_reader_itself(evidence_host):
    # Arrange
    _with_supplement(evidence_host)
    page = get(evidence_host, "single-file.html").getvalue()
    # Act
    body = b"".join(get(evidence_host, "bundle.zip").streaming_content)
    archive = zipfile.ZipFile(io.BytesIO(body))
    first = archive.namelist()[0]
    # Assert
    assert (first, archive.read(first) == page) == (
        f"alice_{TODAY}_wip/index.html",
        True,
    )


def test_the_one_file_reader_carries_the_supplement(evidence_host):
    # Arrange
    _with_supplement(evidence_host)
    # Act
    html = get(evidence_host, "single-file.html").getvalue().decode()
    # Assert: the Main / Supplementary documents are embedded with the reader.
    assert ("supplementary" in html, 'data-lp-embed="pdfUrl"' in html) == (True, True)


@pytest.fixture
def fresh_temp_dir(tmp_path):
    """The system temp directory is *tmp_path*/tmp for this test (TMPDIR)."""
    directory = tmp_path / "tmp"
    directory.mkdir()
    saved = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = str(directory)
    tempfile.tempdir = None  # re-read TMPDIR
    yield directory
    if saved is None:
        os.environ.pop("TMPDIR", None)
    else:
        os.environ["TMPDIR"] = saved
    tempfile.tempdir = None


def test_the_one_file_reader_is_rendered_once_per_version_and_evidence(
    evidence_host, fresh_temp_dir
):
    # Arrange
    cache = fresh_temp_dir / "scitex-live-paper-snapshots"
    first = get(evidence_host, "single-file.html").getvalue()
    cached = list(cache.glob("*.html"))
    # Act: the same paper again, then a new paper version.
    again = get(evidence_host, "single-file.html").getvalue()
    _with_version(evidence_host)
    get(evidence_host, "single-file.html")
    after = list(cache.glob("*.html"))
    # Assert: one cached file, served again byte for byte; a new version adds one.
    assert (len(cached), again == first, len(after)) == (1, True, 2)


def test_a_reader_without_access_gets_no_bundle(evidence_host):
    # Arrange
    evidence_host.client.defaults["HTTP_AUTHORIZATION"] = "Bearer bob"
    # Act
    response = get(evidence_host, "bundle.zip")
    # Assert: alice's bundle is not bob's to download.
    assert response.status_code in {403, 404}
