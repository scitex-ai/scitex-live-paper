"""In a host, every file of a bundle is read inside its project.

A small host serves one project through :func:`scitex_live_paper.mount` and a
directory source: real files, real links, real requests; no mocks. ``MARK`` is
what the files outside the project hold.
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
from scitex_sdk.local import LocalProjectStorage
from scitex_live_paper import BundleContext, BundleSource, mount

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
PLACE = "data/live_paper/bundle"
MARK = "MARK-OF-ANOTHER-PROJECT"
HOST = SimpleNamespace(directory=None, project=None)

#: Each file a reader opens, with content that a page would show.
MEMBERS = {
    "claims.json": json.dumps(
        [{"claim_id": MARK, "file_path": f"{PLACE}/manuscript.pdf", "claim_type": "value"}]
    ),
    "dag.mmd": f"graph TD\n  a[{MARK}]\n",
    "provenance.yaml": f"sessions:\n  s:\n    script: {MARK}\n",
    "state.yaml": f"stage: accepted\njournal: {MARK}\n",
    "self-proof.json": json.dumps({"note": MARK}),
    "manuscript.pdf": f"%PDF-1.4 {MARK}",
    "supplementary.pdf": f"%PDF-1.4 {MARK}",
    "manuscript.pdf-anchors.json": json.dumps({"anchors": {MARK: {}}}),
    "dag-navigation.json": json.dumps({MARK: {"kind": "source"}}),
    "evidence-report.json": json.dumps({
        "schema": "scitex-live-paper.evidence-report",
        "schema_version": "1.7.0",
        "provider": {"name": "reader test"},
        "claims": [{
            "claim_id": "evidence",
            "location": {"file": f"{PLACE}/manuscript.pdf"},
            "stated_text": MARK,
            "state": "not_checkable",
            "reason": MARK,
        }],
    }),
    "source-version.json": json.dumps({"commit": MARK, "sentence": MARK}),
    "live-paper-comments.json": json.dumps(
        {"schema": "scitex-live-paper.comments/v1", "comments": [{"body": MARK}]}
    ),
}

#: Those whose content some answer shows as it is, when the file is the paper's own.
SHOWN = [
    "claims.json",
    "dag.mmd",
    "state.yaml",
    "manuscript.pdf",
    "supplementary.pdf",
    "evidence-report.json",
    "live-paper-comments.json",
]

ADDRESSES = [
    "/",
    "/api/bundle-info",
    "/api/claims",
    "/api/dashboard",
    "/api/dag",
    "/api/pdf",
    "/api/pdf?doc_type=supplementary",
    "/api/download-sizes",
    "/api/claim-coverage",
    "/api/claim-supports",
    "/api/live-status",
    "/api/comments",
    "/api/port/figure/fig",
    "/paper.html",
    "/graph.html",
    "/review.json",
    "/review.txt",
    "/bundle.zip",
    "/single-file.html",
]


class OwnerStorage(LocalProjectStorage):
    def is_guest(self, request):
        return False


def sign_in_owner(get_response):
    def middleware(request):
        request.user = SimpleNamespace(is_authenticated=True, username="owner")
        return get_response(request)

    return middleware


def resolver(request, **_kwargs):
    return BundleContext(
        BundleSource.from_directory(HOST.directory), resource_root=HOST.project
    )


urlpatterns = [path("", include(mount(resolver=resolver)))]


@pytest.fixture
def project(tmp_path):
    root = tmp_path.resolve() / "project"
    shutil.copytree(FIXTURE, root / PLACE)
    bundle = root / PLACE
    (bundle / "claims.json").write_text(json.dumps({"claims": []}))
    HOST.directory, HOST.project = bundle, root
    with override_settings(
        ROOT_URLCONF=__name__,
        SCITEX_APP_MODE="hub",
        SCITEX_LOCAL_PROJECT_ROOT=root.parent,
        SCITEX_PROJECT_PROVIDER="scitex_sdk.local.LocalProjectProvider",
        SCITEX_PROJECT_STORAGE=OwnerStorage,
        MIDDLEWARE=[f"{__name__}.sign_in_owner"],
    ):
        yield root


@pytest.fixture
def outside(tmp_path):
    """Another project's folder: a whole bundle, every file of it marked."""
    folder = tmp_path.resolve() / "outside-folder"
    (folder / "figz").mkdir(parents=True)
    for name, text in MEMBERS.items():
        (folder / name).write_text(text)
    (folder / "figz" / "fig.png").write_text(MARK)
    return folder


def answers() -> bytes:
    """Everything the host answers about the paper, archives unpacked."""
    client = Client(raise_request_exception=False)
    told = []
    for address in ADDRESSES:
        separator = "&" if "?" in address else "?"
        response = client.get(f"{address}{separator}project=project")
        body = b"".join(response) if response.streaming else response.content
        if zipfile.is_zipfile(io.BytesIO(body)):
            archive = zipfile.ZipFile(io.BytesIO(body))
            body = b"".join(archive.read(name) for name in archive.namelist())
        told.append(body)
    return b"\n".join(told)


def tells(outside: Path) -> list[str]:
    """What of the other project the answers contain: its text, its place."""
    import base64

    told = answers()
    coded = base64.b64encode(MARK.encode())[:-4]  # a figure's data: address
    return [
        what
        for what, sign in [
            ("text", MARK.encode()),
            ("figure", coded),
            ("path", outside.name.encode()),
        ]
        if sign in told
    ]


def put_link(place: Path, target: Path) -> None:
    if place.is_dir():
        shutil.rmtree(place)
    elif place.exists():
        place.unlink()
    place.symlink_to(target)


@pytest.mark.parametrize("member", [*MEMBERS, "figz", "figz/fig.png"])
def test_a_linked_member_tells_nothing_of_another_project(project, outside, member):
    # Arrange
    put_link(project / PLACE / member, outside / member)
    # Act
    told = tells(outside)
    # Assert
    assert told == []


@pytest.mark.parametrize(
    "folder", [PLACE, "data/live_paper", "data"], ids=["bundle", "parent", "top"]
)
def test_a_linked_folder_tells_nothing_of_another_project(project, outside, folder):
    # Arrange: the same folders below the link's target, so the paths exist.
    target = outside.parent / "outside-folder-tree"
    shutil.copytree(outside, target / Path(PLACE).relative_to(folder))
    put_link(project / folder, target)
    # Act
    told = tells(outside)
    # Assert
    assert told == []


@pytest.mark.parametrize("member", SHOWN)
def test_the_same_file_of_the_project_itself_is_shown(project, outside, member):
    # Arrange: the control of the tests above, a file in place of the link.
    shutil.copyfile(outside / member, project / PLACE / member)
    # Act
    told = tells(outside)
    # Assert
    assert "text" in told


def test_a_figure_of_the_project_itself_is_shown(project, outside):
    # Arrange
    shutil.copyfile(outside / "figz/fig.png", project / PLACE / "figz/fig.png")
    # Act
    told = tells(outside)
    # Assert
    assert "figure" in told


def test_a_paper_without_a_named_project_is_refused(project, caplog):
    # Arrange
    HOST.project = None
    # Act
    response = Client(raise_request_exception=False).get("/api/claims", {"project": "project"})
    # Assert
    assert (
        response.status_code,
        response.json()["error"],
        "did not name the project" in caplog.text,
    ) == (500, "Article response failed", True)


@pytest.mark.parametrize("member", ["claims.json", "manuscript.pdf"])
def test_a_linked_required_member_is_answered_with_403(project, outside, member):
    # Arrange
    put_link(project / PLACE / member, outside / member)
    # Act
    response = Client(raise_request_exception=False).get("/api/claims", {"project": "project"})
    # Assert
    assert response.status_code == 403


@pytest.mark.parametrize("linked", ["both", "directory", "project"])
def test_a_project_on_a_linked_disk_works(project, linked):
    # Arrange: /data -> /scratch, whichever of the two the host writes.
    disk = project.parent.parent / (project.parent.name + "-data")
    disk.symlink_to(project.parent)
    through = disk / project.name
    HOST.directory = (through if linked != "project" else project) / PLACE
    HOST.project = through if linked != "directory" else project
    # Act
    response = Client(raise_request_exception=False).get("/api/claims", {"project": "project"})
    # Assert
    assert response.status_code == 200


@pytest.mark.parametrize("linked", ["both", "directory", "project"])
def test_loading_compares_both_paths_in_one_form(project, linked):
    # Arrange
    from scitex_live_paper.bundle import load

    disk = project.parent.parent / (project.parent.name + "-data")
    disk.symlink_to(project.parent)
    through = disk / project.name
    directory = (through if linked != "project" else project) / PLACE
    inside = through if linked != "directory" else project
    # Act
    bundle = load(directory, inside=inside)
    # Assert
    assert bundle.root == project / PLACE


# EOF
