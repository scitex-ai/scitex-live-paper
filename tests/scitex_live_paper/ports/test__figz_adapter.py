"""Tests for ``FigzFigureAdapter`` — default figure port over figz/ blobs."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from scitex_live_paper.bundle import load as load_bundle
from scitex_live_paper.ports import FigzFigureAdapter, PortNotFound

FIXTURE_BUNDLE = Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min"


def _bundle_with_figure_blob(tmp_path: Path) -> Path:
    """Copy bundle-min; add a figz blob + a claim carrying its figure_id."""
    overlay = tmp_path / "bundle"
    shutil.copytree(FIXTURE_BUNDLE, overlay)
    (overlay / "figz").mkdir(exist_ok=True)
    (overlay / "figz" / "fig-t1.svg").write_text(
        "<svg>test figure</svg>", encoding="utf-8"
    )
    claims_path = overlay / "claims.json"
    data = json.loads(claims_path.read_text(encoding="utf-8"))
    data["claims"].append(
        {
            "claim_id": "claim_fig_t1",
            "claim_type": "figure",
            "claim_value": "Fig T1 shows something",
            "figure_id": "fig-t1",
            "file_path": "main.tex",
            "source_session": "sess_t",
            "source_file": "scripts/03_analyze.py",
            "source_hash": "abc123",
        }
    )
    claims_path.write_text(json.dumps(data), encoding="utf-8")
    return overlay


def test_figz_adapter_serves_svg_fragment(tmp_path):
    # Arrange
    bundle = load_bundle(_bundle_with_figure_blob(tmp_path))
    # Act
    fragment = FigzFigureAdapter().render_figure(bundle, "fig-t1", {})
    # Assert — envelope + SVG as an image + claim provenance
    assert (
        fragment["figure_id"],
        fragment["html"].startswith('<img class="lp-figure-image" src="data:image/svg+xml;base64,'),
        fragment["provenance"],
    ) == (
        "fig-t1",
        True,
        [
            {"label": "code: scripts/03_analyze.py", "href": "", "path": "scripts/03_analyze.py"},
            {"label": "hash: abc123 (session sess_t)", "href": ""},
            {"label": "figure file: figz/fig-t1.svg", "href": ""},
        ],
    )


def test_figz_adapter_never_inlines_svg_markup(tmp_path):
    # Arrange
    overlay = _bundle_with_figure_blob(tmp_path)
    (overlay / "figz" / "fig-t1.svg").write_text('<svg onload="alert(1)"/>', encoding="utf-8")
    # Act
    fragment = FigzFigureAdapter().render_figure(load_bundle(overlay), "fig-t1", {})
    # Assert
    assert "onload" not in fragment["html"]


def test_figz_adapter_serves_a_figure_no_claim_names(tmp_path):
    # Arrange
    overlay = _bundle_with_figure_blob(tmp_path)
    (overlay / "figz" / "unclaimed.png").write_bytes(b"png")
    # Act
    fragment = FigzFigureAdapter().render_figure(load_bundle(overlay), "unclaimed", {})
    # Assert
    assert (fragment["mime"], fragment["provenance"]) == (
        "image/png", [{"label": "figure file: figz/unclaimed.png", "href": ""}]
    )


@pytest.mark.parametrize("figure_id", ["../claims", "..", "a/b", "a\\b", ""])
def test_figz_adapter_refuses_ids_that_are_not_file_names(tmp_path, figure_id):
    # Arrange
    bundle = load_bundle(_bundle_with_figure_blob(tmp_path))
    # Act
    def act():
        FigzFigureAdapter().render_figure(bundle, figure_id, {})
    # Assert
    with pytest.raises(PortNotFound):
        act()


def test_figz_adapter_unknown_figure_raises_port_not_found(tmp_path):
    # Arrange
    bundle = load_bundle(_bundle_with_figure_blob(tmp_path))
    # Act
    def act():
        FigzFigureAdapter().render_figure(bundle, "nope", {})
    # Assert — no blob for the id → PortNotFound (→ 404)
    with pytest.raises(PortNotFound):
        act()


def test_figz_adapter_missing_blob_raises_port_not_found(tmp_path):
    # Arrange — bundle whose claim names a figure with no blob on disk
    overlay = _bundle_with_figure_blob(tmp_path)
    (overlay / "figz" / "fig-t1.svg").unlink()
    # Act
    def act():
        FigzFigureAdapter().render_figure(load_bundle(overlay), "fig-t1", {})
    # Assert — claim exists, blob gone → PortNotFound (→ 404)
    with pytest.raises(PortNotFound):
        act()


@pytest.mark.parametrize("suffix", [".jpg", ".jpeg"])
def test_figz_adapter_serves_a_jpeg_figure(tmp_path, suffix):
    # Arrange: a figure claim whose source is a JPEG ships figz/<id>.jpg
    overlay = _bundle_with_figure_blob(tmp_path)
    (overlay / "figz" / "fig-t1.svg").unlink()
    (overlay / "figz" / f"fig-t1{suffix}").write_bytes(b"\xff\xd8\xff\xe0jpeg")
    # Act
    fragment = FigzFigureAdapter().render_figure(load_bundle(overlay), "fig-t1", {})
    # Assert
    assert (fragment["mime"], fragment["provenance"][-1]["label"]) == (
        "image/jpeg",
        f"figure file: figz/fig-t1{suffix}",
    )


def test_figz_adapter_prefers_png_over_jpeg_for_one_figure(tmp_path):
    # Arrange
    overlay = _bundle_with_figure_blob(tmp_path)
    (overlay / "figz" / "fig-t1.svg").unlink()
    (overlay / "figz" / "fig-t1.jpg").write_bytes(b"\xff\xd8\xff\xe0jpeg")
    (overlay / "figz" / "fig-t1.png").write_bytes(b"\x89PNG")
    # Act
    fragment = FigzFigureAdapter().render_figure(load_bundle(overlay), "fig-t1", {})
    # Assert
    assert fragment["mime"] == "image/png"


def test_the_figure_names_its_program_as_code_and_the_picture_as_its_source(tmp_path):
    # Arrange: the claim cites the picture; the session that made it records its program.
    overlay = _bundle_with_figure_blob(tmp_path)
    claims_path = overlay / "claims.json"
    data = json.loads(claims_path.read_text())
    listed = data["claims"] if isinstance(data, dict) else data
    listed[-1]["source_file"] = "out/leaf.png"
    claims_path.write_text(json.dumps(data))
    (overlay / "provenance.yaml").write_text(
        yaml.safe_dump({"sessions": {"sess_t": {"script": "scripts/plot.py"}}}))
    # Act
    fragment = FigzFigureAdapter().render_figure(load_bundle(overlay), "fig-t1", {})
    # Assert
    assert [(item["label"], item.get("path")) for item in fragment["provenance"][:2]] == [
        ("code: scripts/plot.py", "scripts/plot.py"), ("source: out/leaf.png", "out/leaf.png")]


def test_a_picture_without_a_recorded_program_is_not_called_code(tmp_path):
    # Arrange
    overlay = _bundle_with_figure_blob(tmp_path)
    claims_path = overlay / "claims.json"
    data = json.loads(claims_path.read_text())
    listed = data["claims"] if isinstance(data, dict) else data
    listed[-1]["source_file"] = "out/leaf.png"
    claims_path.write_text(json.dumps(data))
    # Act
    fragment = FigzFigureAdapter().render_figure(load_bundle(overlay), "fig-t1", {})
    # Assert
    assert fragment["provenance"][0]["label"] == "source: out/leaf.png"
