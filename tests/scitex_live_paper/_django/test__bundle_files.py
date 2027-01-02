"""The bundle's files are read and written inside the project it belongs to.

A small host serves one project from a temp folder: real files and links, real
requests through :func:`scitex_live_paper.mount`, no mocks.
"""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("django")

from django.test import Client, override_settings
from django.urls import include, path
from scitex_sdk import host
from scitex_sdk.host import AccessError
from scitex_sdk.local import LocalProjectStorage

from scitex_live_paper import (
    BundleContext,
    BundleSource,
    mount,
    register_bundle,
    registered_bundles,
)
from scitex_live_paper.bundle import BundleError, load

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
PLACE = "data/live_paper/bundle"
OTHER = "another project's text"
WORKSPACE = SimpleNamespace(root=None, writable=True)


class Storage(LocalProjectStorage):
    """The test host's projects: folders, writable or not."""

    def can_write(self, project_id, request):
        return WORKSPACE.writable

    def is_guest(self, request):
        return False


class Gate:
    """The test host's storage quota: there is room."""

    def require_storage_write(self, project_id, request, incoming_sizes):
        return None


def sign_in(get_response):
    """The test host's session: every request is the same signed-in user."""

    def middleware(request):
        request.user = SimpleNamespace(
            is_authenticated=True, username="reader", get_username=lambda: "reader"
        )
        return get_response(request)

    return middleware


def resolver(request, **_kwargs):
    root = WORKSPACE.root
    return BundleContext(BundleSource.from_bundle(load(root / PLACE, inside=root)))


urlpatterns = [path("", include(mount(resolver=resolver)))]


@pytest.fixture
def project(tmp_path):
    root = tmp_path.resolve() / "projects" / "project"
    shutil.copytree(FIXTURE, root / PLACE)
    WORKSPACE.root, WORKSPACE.writable = root, True
    here = __name__
    with override_settings(
        ROOT_URLCONF=here,
        SCITEX_APP_MODE="hub",
        SCITEX_LOCAL_PROJECT_ROOT=root.parent,
        SCITEX_PROJECT_PROVIDER="scitex_sdk.local.LocalProjectProvider",
        SCITEX_PROJECT_STORAGE=Storage,
        SCITEX_STORAGE_GATE=Gate,
        MIDDLEWARE=[f"{here}.sign_in"],
    ):
        yield root


@pytest.fixture
def outside(tmp_path):
    target = tmp_path.resolve() / "elsewhere"
    target.mkdir()
    (target / "file").write_text(OTHER)
    return target / "file"


@pytest.fixture
def http():
    return Client(raise_request_exception=False)


def link(place: Path, target: Path) -> None:
    if place.exists():
        place.unlink()
    place.symlink_to(target)


def post(http, endpoint, **extra):
    body = {
        "api/event-log": {"schema": "scitex-live-paper.event-log/v1", "events": []},
        "api/comments": {"comment": {"body": "a note", "target": {"claim_id": "c"}}},
    }[endpoint]
    return http.post(f"/{endpoint}?project=project", json.dumps(body), "application/json", **extra)


WRITES = [
    ("api/event-log", "live-paper-events.json"),
    ("api/comments", "live-paper-comments.json"),
]


@pytest.mark.parametrize("endpoint, name", WRITES)
def test_a_member_with_write_access_writes_the_file(project, http, endpoint, name):
    # Arrange
    target = project / PLACE / name
    # Act
    response = post(http, endpoint)
    # Assert
    assert (response.status_code, target.is_file()) == (200, True)


@pytest.mark.parametrize("endpoint, name", WRITES)
def test_a_linked_file_is_not_written(project, outside, http, endpoint, name):
    # Arrange
    link(project / PLACE / name, outside)
    # Act
    response = post(http, endpoint)
    # Assert
    assert (response.status_code, outside.read_text()) == (403, OTHER)


@pytest.mark.parametrize("endpoint, name", WRITES)
def test_a_reader_without_write_access_writes_nothing(project, http, endpoint, name):
    # Arrange
    WORKSPACE.writable = False
    # Act
    response = post(http, endpoint)
    # Assert
    assert (response.status_code, (project / PLACE / name).exists()) == (403, False)


@pytest.mark.parametrize("endpoint, name", WRITES)
def test_a_post_without_the_page_token_writes_nothing(project, endpoint, name):
    # Arrange
    strict = Client(enforce_csrf_checks=True)
    # Act
    response = post(strict, endpoint)
    # Assert
    assert (response.status_code, (project / PLACE / name).exists()) == (403, False)


@pytest.mark.skipif(not hasattr(host, "may_open_project_file"), reason="requires SDK 0.5.44")
def test_a_reader_without_write_access_still_reads_the_paper(project, http):
    # Arrange
    WORKSPACE.writable = False
    # Act
    statuses = [
        http.get(url, {"project": "project"}).status_code
        for url in ("/api/pdf", "/api/claims", "/api/comments", "/bundle.zip")
    ]
    # Assert
    assert statuses == [200, 200, 200, 200]


def test_a_bundle_of_another_project_is_not_written(project, http):
    # Arrange
    (project.parent / "other").mkdir()
    bundle = load(project / PLACE, inside=project)
    from scitex_live_paper._django._bundle_files import bundle_folder_to_write

    request = http.get("/api/ping?project=other").wsgi_request
    # Act
    # Assert
    with pytest.raises(AccessError):
        with bundle_folder_to_write(request, bundle.root, 1):
            pass


@pytest.mark.parametrize(
    "member", ["manuscript.pdf", "claims.json", "dag.mmd", "state.yaml"]
)
def test_a_linked_member_does_not_load(project, outside, member):
    # Arrange
    link(project / PLACE / member, outside)
    # Act
    # Assert
    with pytest.raises(BundleError):
        load(project / PLACE, inside=project)


def test_a_bundle_folder_that_is_a_link_does_not_load(project, tmp_path):
    # Arrange
    shutil.copytree(FIXTURE, tmp_path / "other")
    (project / "linked").symlink_to(tmp_path / "other")
    # Act
    # Assert
    with pytest.raises(BundleError):
        load(project / "linked", inside=project)


def test_a_local_reader_may_link_its_own_files(tmp_path):
    # Arrange
    shutil.copytree(FIXTURE, tmp_path / "bundle")
    pdf = tmp_path / "bundle" / "manuscript.pdf"
    pdf.rename(tmp_path / "paper.pdf")
    pdf.symlink_to(tmp_path / "paper.pdf")
    # Act
    bundle = load(tmp_path / "bundle")
    # Assert
    assert bundle.manuscript_path.read_bytes().startswith(b"%PDF")


def test_a_file_linked_after_loading_is_not_served(project, outside):
    # Arrange
    from scitex_live_paper._django._bundle_files import open_bundle_file
    from scitex_live_paper._django._evidence_files import ResourceError

    bundle = load(project / PLACE, inside=project)
    link(bundle.manuscript_path, outside)
    # Act
    # Assert
    with pytest.raises(ResourceError):
        open_bundle_file(bundle.manuscript_path)


@pytest.mark.skipif(not hasattr(host, "may_open_project_file"), reason="requires SDK 0.5.44")
def test_the_archive_holds_the_bundles_own_files(project, http):
    # Arrange
    claims = json.loads((project / PLACE / "claims.json").read_bytes())["claims"]
    for claim in claims:
        for name in (claim["file_path"], claim["source_file"]):
            if name:
                target = project / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
    # Act
    body = b"".join(http.get("/bundle.zip", {"project": "project"}).streaming_content)
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        name = next(n for n in archive.namelist() if n.endswith("/claims.json"))
        exported = json.loads(archive.read(name))["claims"]
    # Assert
    assert [row["claim_id"] for row in exported] == [row["claim_id"] for row in claims]


def test_the_registry_is_not_written_through_a_link(project, tmp_path):
    # Arrange
    elsewhere = tmp_path / "state"
    elsewhere.mkdir()
    (project / ".scitex").mkdir()
    (project / ".scitex" / "live-paper").symlink_to(elsewhere)
    # Act
    try:
        register_bundle(project, project / PLACE, app="writer")
    except AccessError:
        pass
    # Assert
    assert list(elsewhere.iterdir()) == []


@pytest.mark.parametrize("place", ["../elsewhere", "/etc"])
def test_a_registered_place_outside_the_project_is_left_out(project, place):
    # Arrange
    register_bundle(project, project / PLACE, app="writer")
    registry = project / ".scitex/live-paper/bundles.json"
    data = json.loads(registry.read_text())
    data["bundles"].insert(0, {**data["bundles"][0], "path": place})
    registry.write_text(json.dumps(data))
    # Act
    found = [entry.path for entry in registered_bundles(project)]
    # Assert
    assert found == [PLACE]


# EOF
