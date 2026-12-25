"""Tests for the standalone-serve bundle-context middleware."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("django")

from django.test import RequestFactory
from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django import views
from scitex_live_paper._django.serve_context import (
    LivePaperServeContextMiddleware,
    attach_project_context,
)

FIXTURE_BUNDLE = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
ENV_VAR = "SCITEX_LIVE_PAPER_BUNDLE"


def _run_through_middleware(request, env_dir=None):
    previous = os.environ.get(ENV_VAR)
    if env_dir is None:
        os.environ.pop(ENV_VAR, None)
    else:
        os.environ[ENV_VAR] = str(env_dir)
    try:
        middleware = LivePaperServeContextMiddleware(lambda req: req)
        return middleware(request)
    finally:
        if previous is None:
            os.environ.pop(ENV_VAR, None)
        else:
            os.environ[ENV_VAR] = previous


def test_middleware_attaches_context_from_env_bundle():
    # Arrange
    request = RequestFactory().get("/api/ping")
    # Act
    result = _run_through_middleware(request, FIXTURE_BUNDLE)
    # Assert
    assert isinstance(result.live_paper_context, BundleContext)


def test_middleware_leaves_mount_contexts_alone():
    # Arrange
    sentinel = SimpleNamespace()
    request = RequestFactory().get("/api/ping")
    request.live_paper_context = sentinel
    # Act
    result = _run_through_middleware(request, FIXTURE_BUNDLE)
    # Assert — set-if-absent: host contexts are never clobbered
    assert result.live_paper_context is sentinel


def test_middleware_no_env_no_context():
    # Arrange
    request = RequestFactory().get("/api/ping")
    # Act
    result = _run_through_middleware(request, None)
    # Assert
    assert getattr(result, "live_paper_context", None) is None


def test_port_dispatch_reaches_default_adapter_in_serve_mode():
    # Arrange — request as the standalone middleware leaves it
    request = RequestFactory().get("/api/port/figure/fig-t1")
    _run_through_middleware(request, FIXTURE_BUNDLE)
    # Act
    response = views.api_dispatch(request, "api/port/figure/fig-t1")
    body = json.loads(response.content)
    # Assert — adapter reached (unknown target), not "no adapters"
    assert (response.status_code, "no blob for figure_id" in body["error"]) == (
        404,
        True,
    )


def test_explicit_host_figure_adapter_is_never_overridden():
    # Arrange — host injects its own figure adapter
    from scitex_live_paper.ports import Registry, figure_fragment

    class HostFigure:
        def render_figure(self, bundle, figure_id, options):
            return figure_fragment(
                figure_id, "<svg>host</svg>", [{"label": "h", "href": "h"}]
            )

    request = RequestFactory().get("/api/port/figure/fig-t1")
    request.live_paper_context = BundleContext(
        source=BundleSource.from_directory(FIXTURE_BUNDLE),
        renderers=Registry(),
    )
    request.live_paper_context.renderers.register("figure", HostFigure())
    # Act
    response = views.api_dispatch(request, "api/port/figure/fig-t1")
    # Assert — host adapter served, bundled default did not replace it
    assert (response.status_code, json.loads(response.content)["html"]) == (
        200,
        "<svg>host</svg>",
    )


PROJECT_VAR = "SCITEX_LIVE_PAPER_PROJECT"
REVIEW_SETTINGS = """ai_reviews:
  - {file: one.md, title: Round 1, date: 2026-12-25, model: Some Model}
"""


@pytest.fixture
def pinned_environment():
    """Set the pins of a preview, and put the environment back afterwards."""
    before = {name: os.environ.get(name) for name in (ENV_VAR, PROJECT_VAR)}

    def pin(bundle, project=None):
        for name, value in ((ENV_VAR, bundle), (PROJECT_VAR, project)):
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = str(value)

    yield pin
    pin(before[ENV_VAR], before[PROJECT_VAR])


def _project_with_a_review(tmp_path):
    """A project: the bundle, and one AI review its settings name."""
    project = tmp_path / "project"
    bundle = project / "data" / "live_paper" / "bundle"
    shutil.copytree(FIXTURE_BUNDLE, bundle)
    settings = project / ".scitex" / "live-paper"
    (settings / "reviews").mkdir(parents=True)
    (settings / "reviews" / "one.md").write_text("# Round 1\n\nThe first review.\n")
    (settings / "config.yaml").write_text(REVIEW_SETTINGS)
    return project, bundle


@pytest.mark.parametrize(("with_project", "status"), [(True, 200), (False, 404)])
def test_the_page_of_a_preview_reads_the_project_only_when_named(
    tmp_path, pinned_environment, with_project, status
):
    # Arrange
    project, bundle = _project_with_a_review(tmp_path)
    pinned_environment(bundle, project if with_project else None)
    # Act: the views alone, as under the SDK launcher (no middleware of ours).
    response = views.api_dispatch(RequestFactory().get("/ai-reviews.html"), "ai-reviews.html")
    # Assert
    assert response.status_code == status


def test_a_host_context_is_kept_beside_a_pinned_project(tmp_path, pinned_environment):
    # Arrange
    project, bundle = _project_with_a_review(tmp_path)
    pinned_environment(bundle, project)
    sentinel = SimpleNamespace()
    request = RequestFactory().get("/")
    request.live_paper_context = sentinel
    # Act
    attach_project_context(request)
    # Assert
    assert request.live_paper_context is sentinel
