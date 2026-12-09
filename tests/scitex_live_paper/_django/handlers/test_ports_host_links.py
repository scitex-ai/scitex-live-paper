"""Figure-port provenance links to the host's file page, never a bare path.

Real requests to ``api/port/figure/<id>`` over a real bundle copy, served
by the bundled default figure adapter; the host link function is set on the
request exactly as a mounting host's resolver sets it. No mocks.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("django")

from django.test import RequestFactory
from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django import views
from scitex_live_paper.ports import Registry

FIXTURE_BUNDLE = Path(__file__).resolve().parents[2] / "fixtures" / "bundle-min"
SOURCE = "scripts/03_analyze.py"
RECIPE = "figures/overview.recipe.yaml"


def _bundle(tmp_path: Path) -> Path:
    root = tmp_path / "bundle"
    shutil.copytree(FIXTURE_BUNDLE, root)
    (root / "figz").mkdir(exist_ok=True)
    (root / "figz" / "fig-t1.svg").write_text("<svg/>", encoding="utf-8")
    (root / "scripts").mkdir()
    (root / SOURCE).write_text("print('plot')\n", encoding="utf-8")
    registry = root / "claims.json"
    data = json.loads(registry.read_text(encoding="utf-8"))
    data["claims"].append(
        {
            "claim_id": "claim_fig_t1",
            "claim_type": "figure",
            "figure_id": "fig-t1",
            "file_path": "main.tex",
            "source_file": SOURCE,
            "recipe_path": RECIPE,
            "source_hash": "abc123",
        }
    )
    registry.write_text(json.dumps(data), encoding="utf-8")
    return root


def _figure_fragment(root: Path, links=None, open_with_url=None):
    request = RequestFactory().get("/api/port/figure/fig-t1")
    request.live_paper_context = BundleContext(
        source=BundleSource.from_directory(root), renderers=Registry()
    )
    if links is not None:
        request.live_paper_evidence_links = links
    if open_with_url is not None:
        request.live_paper_open_with_url = open_with_url
    response = views.api_dispatch(request, "api/port/figure/fig-t1")
    return json.loads(response.content)


def _provenance(root: Path, links=None):
    return _figure_fragment(root, links)["provenance"]


def test_figure_source_links_to_the_host_file_page(tmp_path):
    # Arrange
    root = _bundle(tmp_path)
    # Act
    provenance = _provenance(
        root, lambda path: {"file": "/o/p/blob/" + path.as_posix(), "folder": "/o/p/"}
    )
    # Assert
    assert provenance[0] == {"label": "code: " + SOURCE, "href": "/o/p/blob/" + SOURCE}


def test_figure_source_is_text_without_a_host(tmp_path):
    # Arrange
    root = _bundle(tmp_path)
    # Act
    provenance = _provenance(root)
    # Assert
    assert provenance[0] == {"label": "code: " + SOURCE, "href": ""}


def test_figure_source_missing_from_the_project_is_text(tmp_path):
    # Arrange
    root = _bundle(tmp_path)
    (root / SOURCE).unlink()
    # Act
    provenance = _provenance(
        root, lambda path: {"file": "/o/p/blob/" + path.as_posix()}
    )
    # Assert
    assert provenance[0]["href"] == ""


def test_no_provenance_entry_has_a_relative_or_fragment_link(tmp_path):
    # Arrange
    root = _bundle(tmp_path)
    # Act
    provenance = _provenance(root)
    # Assert
    assert [item["href"] for item in provenance] == ["", "", ""]


def test_figure_recipe_requires_a_host_open_with_endpoint(tmp_path):
    # Arrange
    root = _bundle(tmp_path)
    # Act
    standalone = _figure_fragment(root)
    hosted = _figure_fragment(root, open_with_url="/open-with/")

    # Assert
    assert ("recipe_path" in standalone, hosted["recipe_path"]) == (False, RECIPE)
