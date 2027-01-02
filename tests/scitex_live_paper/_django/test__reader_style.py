"""Check reader theme scope through the real view and SDK providers."""

import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.test import RequestFactory, override_settings
from scitex_sdk.local import LocalProjectStorage
from scitex_sdk.ui.project_scope import ProjectSelection

from scitex_live_paper import BundleContext, BundleSource, RendererOptions
from scitex_live_paper._django.views import viewer_page

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"


@pytest.fixture
def reader_workspace(tmp_path):
    project = tmp_path / "workspaces" / "paper"
    bundle = project / ".scitex/live_paper/bundle"
    shutil.copytree(_FIXTURE, bundle)
    subprocess.run(["git", "init", "-q", str(project)], check=True)

    settings_file = project / ".scitex/live-paper/config.yaml"
    settings_file.parent.mkdir()
    user_state = tmp_path / "user-state"
    user_file = user_state / "live-paper/config.yaml"
    user_file.parent.mkdir(parents=True)
    previous = {
        key: os.environ.get(key) for key in ("SCITEX_DIR", "SCITEX_LIVE_PAPER_BUNDLE")
    }
    os.environ.update(SCITEX_DIR=str(user_state), SCITEX_LIVE_PAPER_BUNDLE=str(bundle))
    try:
        yield project, bundle, settings_file, user_file
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@pytest.mark.parametrize(
    ("project_config", "user_config", "expected"),
    [
        ("theme: light\n", "theme: dark\n", "light"),
        ("theme: auto\n", "theme: dark\n", "system"),
        ("theme: [\n", "theme: light\n", "light"),
        (None, "theme: dark\n", "dark"),
        (None, None, "system"),
    ],
)
def test_standalone_reader_uses_project_and_user_theme_order(
    client, reader_workspace, project_config, user_config, expected
):
    # Arrange
    _, _, project_file, user_file = reader_workspace
    for path, config in ((project_file, project_config), (user_file, user_config)):
        if config is not None:
            path.write_text(config)
    # Act
    html = client.get("/").content.decode()
    # Assert
    assert f'data-theme-default="{expected}"' in html


def test_sdk_launcher_view_reads_the_pinned_bundle_without_middleware(reader_workspace):
    # Arrange
    _, _, project_file, _ = reader_workspace
    project_file.write_text("theme: light\n")
    # Act
    html = viewer_page(RequestFactory().get("/")).content.decode()
    # Assert
    assert 'data-theme-default="light"' in html


def test_standalone_reader_theme_preserves_manuscript_bytes(client, reader_workspace):
    # Arrange
    _, bundle, project_file, _ = reader_workspace
    project_file.write_text("theme: dark\n")
    # Act
    response = client.get("/api/pdf")
    content = b"".join(response.streaming_content)
    # Assert
    assert content == (bundle / "manuscript.pdf").read_bytes()


class OwnerStorage(LocalProjectStorage):
    def is_guest(self, request):
        return False


@pytest.fixture
def mounted_reader(reader_workspace):
    project, bundle, project_file, user_file = reader_workspace
    with override_settings(
        SCITEX_APP_MODE="hub",
        SCITEX_LOCAL_PROJECT_ROOT=project.parent,
        SCITEX_PROJECT_PROVIDER="scitex_sdk.local.LocalProjectProvider",
        SCITEX_PROJECT_STORAGE=OwnerStorage,
    ):
        request = RequestFactory().get("/?project=paper")
        request.user = SimpleNamespace(is_authenticated=True, username="reader")
        request.live_paper_view_selection = ProjectSelection("project", "paper")
        request.live_paper_context = BundleContext(
            BundleSource.from_directory(bundle), resource_root=project
        )
        yield request, project_file, user_file


def test_mounted_project_styles_only_the_reader_pane(mounted_reader):
    # Arrange
    request, project_file, user_file = mounted_reader
    project_file.write_text("theme: light\n")
    user_file.write_text("theme: dark\n")
    # Act
    html = viewer_page(request).content.decode()
    # Assert
    assert (
        'data-theme-default="system"' in html,
        'id="live-paper-root" data-theme="light"' in html,
    ) == (True, True)


def test_mounted_reader_ignores_process_user_style(mounted_reader):
    # Arrange
    request, _, user_file = mounted_reader
    user_file.write_text("theme: dark\n")
    # Act
    html = viewer_page(request).content.decode()
    # Assert
    assert 'id="live-paper-root" data-theme=' not in html


def test_mounted_reader_ignores_style_from_a_different_project(mounted_reader):
    # Arrange
    request, project_file, _ = mounted_reader
    other_project = project_file.parents[2].parent / "other"
    other_project.mkdir()
    subprocess.run(["git", "init", "-q", str(other_project)], check=True)
    other_config = other_project / ".scitex/live-paper/config.yaml"
    other_config.parent.mkdir(parents=True)
    other_config.write_text("theme: dark\n")
    request.GET = request.GET.copy()
    request.GET["project"] = "other"
    # Act
    html = viewer_page(request).content.decode()
    # Assert
    assert 'id="live-paper-root" data-theme=' not in html


def test_mounted_explicit_renderer_theme_takes_precedence(mounted_reader):
    # Arrange
    request, project_file, _ = mounted_reader
    project_file.write_text("theme: light\n")
    request.live_paper_context = BundleContext(
        request.live_paper_context.source,
        resource_root=request.live_paper_context.resource_root,
        options=RendererOptions(theme="dark", embed_mode=True),
    )
    # Act
    html = viewer_page(request).content.decode()
    # Assert
    assert '<html lang="en" data-theme="dark">' in html
