"""The hub's one-file download names the paper version it was made from.

A reviewer who downloads the reader as one file and reads it later must still
see which version it is: the host's ``paper-version/2`` record (from the
project's repository) travels into the file's header, ``<title>``,
``<meta>`` and evidence panel.

No mocks: the real mount, resolver and handler, a copied fixture bundle,
Django's test client.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytest.importorskip("django")

from django.test import Client, override_settings
from django.urls import include, path
from scitex_live_paper import BundleContext, BundleSource, mount

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "bundle-min"
RECORD = {
    "schema": "paper-version/2",
    "tag": "v1.2.0",
    "changes": 0,
    "commit": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    "date": "2026-12-01T10:00:00+09:00",
}


def _download(tmp_path: Path, record) -> str:
    root = tmp_path / "alice"
    shutil.copytree(FIXTURE, root)
    context = BundleContext(
        source=BundleSource.from_directory(root),
        resource_root=root,
        api_base="/mounted/paper/api/",
        paper_version=record,
    )
    urlconf = type(
        "VersionURLConf",
        (),
        {
            "urlpatterns": [
                path("mounted/paper/", include(mount(resolver=lambda r, **_: context)))
            ]
        },
    )
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver"]):
        response = Client().get("/mounted/paper/single-file.html", {"project": "alice"})
    assert response.status_code == 200
    return response.getvalue().decode()


def test_the_one_file_download_names_the_host_version(tmp_path):
    # Arrange
    record = RECORD
    # Act
    html = _download(tmp_path, record)
    # Assert
    assert [
        mark
        for mark in (
            "· v1.2.0 · 2026-12-01</title>",
            '<meta name="scitex-paper-version" content="v1.2.0 · 2026-12-01">',
            ">v1.2.0 · 2026-12-01</span>",
            "Paper version: v1.2.0 · 2026-12-01</p>",
        )
        if mark not in html
    ] == []


def test_the_one_file_download_without_a_record_says_version_unknown(tmp_path):
    # Arrange
    record = None
    # Act
    html = _download(tmp_path, record)
    # Assert
    assert '<meta name="scitex-paper-version" content="version unknown">' in html
