"""``api/download-sizes`` through a real mounted host (no mocks).

The PDF's size is the file's (exact); the highlighted-PDF exports are about
the PDF's size (not exact); the one-file HTML and the evidence bundle are
built on request (``generated=1``) and their sizes are exactly the bytes the
download then serves; without ``generated`` they are not given; a reader
without access gets no sizes.
"""

from __future__ import annotations

import os
import tempfile

import pytest

from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture


@pytest.fixture
def fresh_temp_dir(tmp_path):
    """The system temp directory (the snapshot cache's home) is per test."""
    directory = tmp_path / "tmp"
    directory.mkdir()
    saved = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = str(directory)
    tempfile.tempdir = None
    yield directory
    if saved is None:
        os.environ.pop("TMPDIR", None)
    else:
        os.environ["TMPDIR"] = saved
    tempfile.tempdir = None


def test_the_pdf_size_is_the_files_and_the_exports_are_about_it(evidence_host):
    # Arrange
    pdf = (evidence_host.roots["alice"] / "manuscript.pdf").stat().st_size
    # Act
    sizes = get(evidence_host, "api/download-sizes").json()
    # Assert
    assert sizes == {
        "pdf": {"bytes": pdf, "exact": True},
        "supplementary": None,
        "pdf_exports": {"bytes": pdf, "exact": False},
        "html": None,
        "zip": None,
    }


def test_generated_downloads_are_sized_exactly_as_they_are_served(
    evidence_host, fresh_temp_dir
):
    # Arrange
    sizes = get(evidence_host, "api/download-sizes", generated="1").json()
    # Act
    html = len(get(evidence_host, "single-file.html").content)
    zip_bytes = len(b"".join(get(evidence_host, "bundle.zip").streaming_content))
    # Assert
    assert (sizes["html"], sizes["zip"]) == (
        {"bytes": html, "exact": True},
        {"bytes": zip_bytes, "exact": True},
    )


def test_a_reader_without_access_gets_no_sizes(evidence_host):
    # Arrange
    evidence_host.client.defaults["HTTP_AUTHORIZATION"] = "Bearer bob"
    # Act
    response = get(evidence_host, "api/download-sizes")
    # Assert
    assert response.status_code in {403, 404}
