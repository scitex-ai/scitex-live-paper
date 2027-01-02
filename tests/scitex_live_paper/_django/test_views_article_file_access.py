"""Hosted article file access is checked on the actual request."""

import io
import subprocess
import zipfile
from shutil import copytree
from types import SimpleNamespace

import pytest
from django.test import RequestFactory, override_settings
from scitex_sdk import host
from scitex_sdk.grades import Place
from scitex_sdk.local import LocalProjectStorage

from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django.views import api_dispatch


@pytest.fixture
def article(tmp_path, bundle_env):
    root = tmp_path / "paper"
    bundle = root / "published"
    copytree(bundle_env, bundle)
    (bundle / "supplementary.pdf").write_bytes(b"member attachment")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root, bundle


def test_hosted_direct_attachment_requires_project_authorization(article):
    # Arrange
    root, bundle = article
    request = RequestFactory().get("/api/pdf", {"doc_type": "supplementary"})
    request.user = SimpleNamespace(is_authenticated=False)
    request.live_paper_context = BundleContext(
        BundleSource.from_directory(bundle), resource_root=root
    )
    # Act
    with override_settings(SCITEX_APP_MODE="hub"):
        response = api_dispatch(request, "api/pdf")
        try:
            status = response.status_code
        finally:
            response.close()
    # Assert
    assert status == 401


class ArticleStorage(LocalProjectStorage):
    """Local project storage with the audience supplied by the test host."""

    def is_guest(self, request):
        return request.user.username == "guest"


_requires_guest_policy = pytest.mark.skipif(
    not hasattr(host, "may_open_project_file"), reason="requires SDK 0.5.44"
)


def _published_request(article, username, endpoint, **query):
    root, bundle = article
    request = RequestFactory().get(f"/{endpoint}", {"project": "paper", **query})
    request.user = SimpleNamespace(is_authenticated=True, username=username)
    request.live_paper_context = BundleContext(
        BundleSource.from_directory(bundle),
        resource_root=root,
        file_places=(
            Place("published", "public", members_only=False),
            Place("published/supplementary.pdf", "public", members_only=True),
        ),
    )
    return request


@pytest.fixture
def hosted_article(article):
    root, _ = article
    with override_settings(
        SCITEX_APP_MODE="hub",
        SCITEX_LOCAL_PROJECT_ROOT=root.parent,
        SCITEX_PROJECT_PROVIDER="scitex_sdk.local.LocalProjectProvider",
        SCITEX_PROJECT_STORAGE=ArticleStorage,
    ):
        yield article


@_requires_guest_policy
@pytest.mark.parametrize(
    ("username", "doc_type", "expected_status"),
    [
        ("guest", "manuscript", 200),
        ("guest", "supplementary", 404),
        ("member", "supplementary", 200),
    ],
)
def test_hosted_pdf_applies_sdk_file_audience(
    hosted_article, username, doc_type, expected_status
):
    # Arrange
    endpoint = "api/pdf"
    request = _published_request(hosted_article, username, endpoint, doc_type=doc_type)
    # Act
    response = api_dispatch(request, endpoint)
    try:
        status = response.status_code
    finally:
        response.close()
    # Assert
    assert status == expected_status


def _included_pdfs(request):
    response = api_dispatch(request, "bundle.zip")
    try:
        with zipfile.ZipFile(
            io.BytesIO(b"".join(response.streaming_content))
        ) as archive:
            return {
                name.rsplit("/", 1)[-1]
                for name in archive.namelist()
                if name.endswith(".pdf")
            }
    finally:
        response.close()


@_requires_guest_policy
def test_hosted_archive_excludes_member_pdf_after_member_download(hosted_article):
    # Arrange
    member = _published_request(hosted_article, "member", "bundle.zip")
    guest = _published_request(hosted_article, "guest", "bundle.zip")
    # Act
    included = _included_pdfs(member), _included_pdfs(guest)
    # Assert
    assert included == (
        {"manuscript.pdf", "supplementary.pdf"},
        {"manuscript.pdf"},
    )
