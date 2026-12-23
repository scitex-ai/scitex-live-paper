"""Every static surface names the paper's version (contract ``paper-version/2``).

The viewer, the annotated paper page, the claims, index and graph pages, and
both one-file exports (``pack_page`` and ``pack_viewer``) carry the version
beside the project label, in ``<title>``, in ``<meta name="scitex-paper-version">``
and in the evidence panel's header, so a screenshot or a printed page names
the version read. A bundle that records nothing shows no version line.

No mocks: real bundles (copied fixtures, a reference provider's report), the
real renderers and packers.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper._cli.render import render_site
from scitex_live_paper._renderer.single_file import pack_page, pack_viewer
from scitex_live_paper._renderer.viewer import render_viewer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from _reference_provider import (  # noqa: F401
    ref_bundle,
    ref_project,
    ref_report,
    ref_report_file,
)

BUNDLE_MIN = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"
STATE = "stage: draft\nversion: paper-v0.3\nbuilt_at: 2026-12-03\n"
LABEL = "paper-v0.3 · 2026-12-03"
HOST = {
    "schema": "paper-version/2",
    "tag": None,
    "changes": 7,
    "commit": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
    "date": "2026-12-14T09:00:00+09:00",
}


def _viewer(tmp_path: Path, state: str | None = None, **kwargs) -> str:
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    if state is not None:
        (bundle / "state.yaml").write_text(state)
    out = render_viewer(bundle_module.load(bundle), tmp_path / "site", **kwargs)
    return out.viewer_html.read_text(encoding="utf-8")


def _marks(label: str) -> list[str]:
    """The four places a page names the version."""
    return [
        f"· {label}</title>",
        f'<meta name="scitex-paper-version" content="{label}">',
        f'title="Paper version">{label}</span>',
        f"Paper version: {label}</p>",
    ]


def test_the_viewer_names_the_bundle_version_everywhere(tmp_path):
    # Arrange
    state = STATE
    # Act
    html = _viewer(tmp_path, state)
    # Assert
    assert [m for m in _marks(LABEL) if m not in html] == []


def test_the_viewer_fallback_header_line_names_the_version(tmp_path):
    # Arrange: file:// shows this line (module scripts do not run there).
    state = STATE
    # Act
    html = _viewer(tmp_path, state)
    # Assert
    assert (
        f'<p class="lp-static-header-fallback">SciTeX Live Paper · {LABEL}</p>' in html
    )


def test_without_a_record_the_viewer_shows_no_version(tmp_path):
    # Arrange: bundle-min has no state.yaml.
    state = None
    # Act
    html = _viewer(tmp_path, state)
    # Assert
    # Programs still find it in <meta>; a reader would take it for a fault.
    assert (html.count("version unknown"), "data-lp-paper-version" in html) == (
        1,
        False,
    )


def test_the_host_record_names_a_draft_by_its_commit(tmp_path):
    # Arrange
    record = HOST
    # Act
    html = _viewer(tmp_path, STATE, paper_version=record)
    # Assert
    assert (
        '<meta name="scitex-paper-version" content="draft a1b2c3d · 2026-12-14">'
        in html
    )


def test_the_one_file_viewer_keeps_the_version(tmp_path):
    # Arrange
    _viewer(tmp_path, STATE)
    # Act
    packed = pack_viewer(tmp_path / "site" / "viewer.html", tmp_path / "one.html")
    html = packed.path.read_text(encoding="utf-8")
    # Assert
    assert [m for m in _marks(LABEL) if m not in html] == []


@pytest.fixture
def versioned_site(tmp_path, ref_bundle, ref_report_file, ref_project):
    (Path(ref_bundle) / "state.yaml").write_text(STATE)
    out = tmp_path / "site"
    result = render_site(
        ref_bundle, out, evidence_report=ref_report_file, evidence_root=ref_project
    )
    return out, result


def test_the_paper_page_names_the_version_everywhere(versioned_site):
    # Arrange
    out, _result = versioned_site
    # Act
    html = (out / "paper.html").read_text(encoding="utf-8")
    # Assert
    assert [m for m in _marks(LABEL) if m not in html] == []


def test_the_one_file_paper_keeps_the_version(versioned_site, tmp_path):
    # Arrange
    out, _result = versioned_site
    # Act
    html = pack_page(out / "paper.html", tmp_path / "one.html").path.read_text("utf-8")
    # Assert
    assert [m for m in _marks(LABEL) if m not in html] == []


@pytest.mark.parametrize("page", ["index.html", "claims.html", "dag.html"])
def test_every_other_page_names_the_version(versioned_site, page):
    # Arrange
    out, _result = versioned_site
    # Act
    html = (out / page).read_text(encoding="utf-8")
    # Assert
    assert [m for m in _marks(LABEL)[:3] if m not in html] == []


def test_a_claim_graph_page_names_the_version(versioned_site):
    # Arrange
    out, result = versioned_site
    graph = next(p for p in out.glob("*.html") if p.name.startswith("claim-"))
    # Act
    html = graph.read_text(encoding="utf-8")
    # Assert
    assert f'<meta name="scitex-paper-version" content="{LABEL}">' in html


def test_render_site_takes_a_host_record(tmp_path):
    # Arrange
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    # Act
    result = render_site(bundle, tmp_path / "site", paper_version=HOST)
    # Assert
    assert "draft a1b2c3d · 2026-12-14</title>" in result.index_html.read_text("utf-8")


def test_a_malformed_state_yaml_record_is_reported(tmp_path):
    # Arrange
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE_MIN, bundle)
    (bundle / "state.yaml").write_text(
        "stage: draft\npaper_version:\n  schema: paper-version/2\n  commit: zz\n"
    )
    # Act
    try:
        bundle_module.load(bundle)
        message = ""
    except bundle_module.BundleError as exc:
        message = str(exc)
    # Assert
    assert "paper_version" in message


def test_a_state_yaml_record_reaches_the_viewer(tmp_path):
    # Arrange
    state = "stage: draft\npaper_version: " + json.dumps(HOST) + "\n"
    # Act
    html = _viewer(tmp_path, state)
    # Assert
    assert "Paper version: draft a1b2c3d · 2026-12-14</p>" in html
