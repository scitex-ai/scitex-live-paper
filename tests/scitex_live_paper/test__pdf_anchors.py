"""Tests for the one shared PDF anchors reader (``scitex_live_paper._pdf_anchors``).

Every consumer reads anchors through ``bundle.load()``, so these tests go
through ``load()`` as well as the reader itself.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from scitex_live_paper._pdf_anchors import (
    MAX_SIDECAR_BYTES,
    pdf_anchor_issues,
    read_pdf_anchors,
)
from scitex_live_paper.bundle import load

PDF = Path(__file__).resolve().parent / "fixtures" / "bundle-min" / "manuscript.pdf"
WRITER_NAME = "manuscript.pdf-anchors.json"
LEGACY_NAME = "pdf-anchors.json"
ANCHOR = {"page": 2, "bbox": [100.0, 200.0, 110.0, 212.0]}
OTHER = {"page": 1, "bbox": [10.0, 20.0, 30.0, 40.0]}


def make_root(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()
    shutil.copyfile(PDF, root / "manuscript.pdf")
    (root / "claims.json").write_text(
        json.dumps(
            {
                "claims": [
                    {"claim_id": "c1", "file_path": "x.tex", "claim_type": "value"}
                ]
            }
        ),
        encoding="utf-8",
    )
    return root


def write_sidecar(path, anchors, *, sha=None):
    digest = sha or hashlib.sha256(PDF.read_bytes()).hexdigest()
    path.write_text(json.dumps({"pdf_sha256": digest, "anchors": anchors}))


def read(root):
    return read_pdf_anchors(root, root / "manuscript.pdf")


@pytest.mark.parametrize("name", [WRITER_NAME, LEGACY_NAME])
def test_both_sidecar_names_are_accepted(tmp_path, name):
    # Arrange
    root = make_root(tmp_path)
    write_sidecar(root / name, {"c1": ANCHOR})
    # Act
    loaded = load(root)
    # Assert
    assert (loaded.pdf_anchors_path.name, loaded.claims[0].extras["anchor"]) == (
        name,
        ANCHOR,
    )


def test_writer_name_takes_precedence_over_legacy_name(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    write_sidecar(root / WRITER_NAME, {"c1": ANCHOR})
    write_sidecar(root / LEGACY_NAME, {"c1": OTHER})
    # Act
    path, anchors = read(root)
    # Assert
    assert (path.name, anchors) == (WRITER_NAME, {"c1": ANCHOR})


def test_stale_writer_sidecar_falls_back_to_current_legacy_sidecar(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    write_sidecar(root / WRITER_NAME, {"c1": ANCHOR}, sha="0" * 64)
    write_sidecar(root / LEGACY_NAME, {"c1": OTHER})
    # Act
    path, anchors = read(root)
    # Assert
    assert (path.name, anchors) == (LEGACY_NAME, {"c1": OTHER})


@pytest.mark.parametrize("name", [WRITER_NAME, LEGACY_NAME])
def test_stale_sidecar_is_ignored(tmp_path, name):
    # Arrange
    root = make_root(tmp_path)
    write_sidecar(root / name, {"c1": ANCHOR}, sha="0" * 64)
    # Act
    loaded = load(root)
    # Assert
    assert (
        loaded.pdf_anchors_path,
        loaded.pdf_anchors,
        "anchor" in loaded.claims[0].extras,
    ) == (
        None,
        {},
        False,
    )


@pytest.mark.parametrize("name", [WRITER_NAME, LEGACY_NAME])
def test_symlinked_sidecar_is_refused(tmp_path, name):
    # Arrange
    root = make_root(tmp_path)
    outside = tmp_path / "outside.json"
    write_sidecar(outside, {"c1": ANCHOR})
    (root / name).symlink_to(outside)
    # Act
    loaded = load(root)
    # Assert
    assert (loaded.pdf_anchors_path, loaded.pdf_anchors) == (None, {})


def test_symlinked_manuscript_outside_bundle_is_refused(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    outside_pdf = tmp_path / "elsewhere.pdf"
    (root / "manuscript.pdf").rename(outside_pdf)
    (root / "manuscript.pdf").symlink_to(outside_pdf)
    write_sidecar(root / WRITER_NAME, {"c1": ANCHOR})
    # Act
    path, anchors = read(root)
    # Assert
    assert (path, anchors) == (None, {})


@pytest.mark.parametrize("name", [WRITER_NAME, LEGACY_NAME])
def test_oversized_sidecar_is_refused(tmp_path, name):
    # Arrange
    root = make_root(tmp_path)
    digest = hashlib.sha256(PDF.read_bytes()).hexdigest()
    body = json.dumps({"pdf_sha256": digest, "anchors": {"c1": ANCHOR}, "pad": ""})
    padded = body[:-2] + " " * (MAX_SIDECAR_BYTES + 1 - len(body)) + body[-2:]
    (root / name).write_text(padded)
    # Act
    path, anchors = read(root)
    # Assert
    assert (len(padded) > MAX_SIDECAR_BYTES, path, anchors) == (True, None, {})


def test_sidecar_that_is_not_a_regular_file_is_refused(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    (root / WRITER_NAME).mkdir()
    # Act
    path, anchors = read(root)
    # Assert
    assert (path, anchors) == (None, {})


@pytest.mark.parametrize(
    "anchor",
    [
        {"page": 0, "bbox": [1, 2, 3, 4]},
        {"page": 1.0, "bbox": [1, 2, 3, 4]},
        {"page": True, "bbox": [1, 2, 3, 4]},
        {"page": 1, "bbox": [1, 2, 3]},
        {"page": 1, "bbox": [3, 2, 1, 4]},
        {"page": 1, "bbox": [1, 4, 3, 2]},
        {"page": 1, "bbox": [1, 2, 3, "4"]},
        {"page": 1, "bbox": [1, 2, 3, 1e9]},
        {"page": 1, "bbox": "1 2 3 4"},
        "not-an-anchor",
    ],
)
def test_malformed_boxes_are_dropped(tmp_path, anchor):
    # Arrange
    root = make_root(tmp_path)
    write_sidecar(root / WRITER_NAME, {"bad": anchor, "c1": ANCHOR})
    # Act
    _, anchors = read(root)
    # Assert
    assert anchors == {"c1": ANCHOR}


def test_non_finite_coordinates_are_dropped(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    digest = hashlib.sha256(PDF.read_bytes()).hexdigest()
    (root / WRITER_NAME).write_text(
        '{"pdf_sha256": "%s", "anchors": {"bad": {"page": 1, "bbox": [0, 0, NaN, Infinity]}}}'
        % digest
    )
    # Act
    _, anchors = read(root)
    # Assert
    assert anchors == {}


@pytest.mark.parametrize("payload", ["[]", "{", '{"anchors": []}', '{"pdf_sha256": 1}'])
def test_malformed_sidecar_is_ignored(tmp_path, payload):
    # Arrange
    root = make_root(tmp_path)
    (root / WRITER_NAME).write_text(payload)
    # Act
    path, anchors = read(root)
    # Assert
    assert (path, anchors) == (None, {})


def test_claims_without_a_sidecar_anchor_keep_their_inline_anchor(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    (root / "claims.json").write_text(
        json.dumps(
            {
                "claims": [
                    {
                        "claim_id": "c1",
                        "file_path": "x.tex",
                        "claim_type": "value",
                        "anchor": OTHER,
                    },
                    {
                        "claim_id": "c2",
                        "file_path": "x.tex",
                        "claim_type": "value",
                        "anchor": OTHER,
                    },
                ]
            }
        )
    )
    write_sidecar(root / WRITER_NAME, {"c1": ANCHOR})
    # Act
    loaded = load(root)
    # Assert
    assert [c.extras["anchor"] for c in loaded.claims] == [ANCHOR, OTHER]


def test_bar_x_of_a_figure_anchor_reaches_the_claim(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    figure = {**ANCHOR, "kind": "figure", "bar_x": 70.5}
    write_sidecar(root / WRITER_NAME, {"c1": figure})
    # Act
    loaded = load(root)
    # Assert
    assert loaded.claims[0].extras["anchor"] == {**ANCHOR, "bar_x": 70.5}


@pytest.mark.parametrize("bad", ["70", None, float("inf"), 10_000_000])
def test_invalid_bar_x_is_dropped_and_the_anchor_kept(tmp_path, bad):
    # Arrange
    root = make_root(tmp_path)
    write_sidecar(root / WRITER_NAME, {"c1": {**ANCHOR, "bar_x": bad}})
    # Act
    path, anchors = read(root)
    # Assert
    assert anchors == {"c1": ANCHOR}


def test_invalid_bar_x_is_reported_as_an_issue(tmp_path):
    # Arrange
    root = make_root(tmp_path)
    write_sidecar(root / WRITER_NAME, {"c1": {**ANCHOR, "bar_x": "70"}})
    # Act
    issues = pdf_anchor_issues(root, root / "manuscript.pdf")
    # Assert
    assert any("bar_x" in issue for issue in issues)
