"""No-mocks tests for ``api/pdf`` — ported from scitex_writer's handle_pdf.

The handler serves the bundle's manuscript PDF bytes via Django's
``FileResponse``, with ``?doc_type=`` parameter (for writer adoption)
and ``?download=`` to flip inline preview → attachment.

All collaborators are real: real Django test ``Client``, real
``bundle.load()`` against the in-tree fixtures (``bundle-min`` ships a
placeholder ``manuscript.pdf``; ``bundle-accepted`` mirrors the same).
No ``monkeypatch``, no ``mock.patch``.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("django")

from django.test import Client
from scitex_live_paper._django import services

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
BUNDLE_MIN = FIXTURES / "bundle-min"
BUNDLE_ACCEPTED = FIXTURES / "bundle-accepted"


@pytest.fixture
def env_snapshot() -> Iterator[None]:
    snap = dict(os.environ)
    try:
        yield
    finally:
        for key in list(os.environ):
            if key not in snap:
                del os.environ[key]
        for key, value in snap.items():
            os.environ[key] = value


@pytest.fixture
def client() -> Client:
    return Client()


def _pin(path: Path) -> None:
    os.environ["SCITEX_LIVE_PAPER_BUNDLE"] = str(path)
    services.clear_cache()


# ──────────────────────────────────────────────────────────────────
# Happy path — GET /api/pdf returns the manuscript bytes
# ──────────────────────────────────────────────────────────────────


def test_api_pdf_returns_200(client, env_snapshot):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    response = client.get("/api/pdf")
    # Assert
    assert response.status_code == 200


def test_api_pdf_serves_application_pdf_content_type(client, env_snapshot):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    response = client.get("/api/pdf")
    # Assert
    assert response["Content-Type"].startswith("application/pdf")


def test_api_pdf_returns_manuscript_bytes(client, env_snapshot):
    # Arrange
    _pin(BUNDLE_MIN)
    expected = (BUNDLE_MIN / "manuscript.pdf").read_bytes()
    response = client.get("/api/pdf")
    # Act
    body = b"".join(response.streaming_content)
    # Assert
    assert body == expected


def test_api_pdf_filename_matches_bundle_manuscript_name(client, env_snapshot):
    # Arrange
    _pin(BUNDLE_MIN)
    response = client.get("/api/pdf")
    # Act
    disposition = response.get("Content-Disposition", "")
    # Assert
    assert "manuscript.pdf" in disposition


# ──────────────────────────────────────────────────────────────────
# ?download=1 — Content-Disposition: attachment
# ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", "True", "ON"])
def test_api_pdf_download_truthy_sets_attachment__assert_attachment_in_disposition(
    client, env_snapshot, value
):
    # Arrange
    _pin(BUNDLE_MIN)
    response = client.get(f"/api/pdf?download={value}")
    # Act
    disposition = response.get("Content-Disposition", "")
    # Assert
    assert "attachment" in disposition


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", "True", "ON"])
def test_api_pdf_download_names_the_file_after_the_paper_and_its_version(
    client, env_snapshot, value
):
    # Arrange
    _pin(BUNDLE_MIN)
    response = client.get(f"/api/pdf?download={value}")
    # Act
    disposition = response.get("Content-Disposition", "")
    # Assert: <project>_<date>_<commit>.pdf ("paper" with no project; "wip"
    # with no recorded commit).
    assert re.search(r'filename="paper_\d{4}-\d{2}-\d{2}_[0-9a-z]+\.pdf"', disposition)


@pytest.mark.parametrize("value", ["0", "false", "no", "", "random"])
def test_api_pdf_download_falsy_stays_inline(client, env_snapshot, value):
    # Arrange
    _pin(BUNDLE_MIN)
    response = client.get(f"/api/pdf?download={value}")
    # Act
    disposition = response.get("Content-Disposition", "")
    # Assert
    assert "attachment" not in disposition


# ──────────────────────────────────────────────────────────────────
# doc_type — manuscript today; supplementary/revision reserved
# ──────────────────────────────────────────────────────────────────


def test_api_pdf_doc_type_manuscript_works(client, env_snapshot):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    response = client.get("/api/pdf?doc_type=manuscript")
    # Assert
    assert response.status_code == 200


@pytest.mark.parametrize("doc_type", ["supplementary", "revision"])
def test_api_pdf_supplementary_revision_404_with_clear_message__assert_response_status_code_404(
    client, env_snapshot, doc_type
):
    # surfaces a clean 404 + message so callers know it's a layout
    # limitation, not a missing file.
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    response = client.get(f"/api/pdf?doc_type={doc_type}")
    # Assert
    assert response.status_code == 404


@pytest.mark.parametrize("doc_type", ["supplementary", "revision"])
def test_api_pdf_supplementary_revision_404_with_clear_message__assert_doc_type_in_body_error(
    client, env_snapshot, doc_type
):
    # surfaces a clean 404 + message so callers know it's a layout
    # limitation, not a missing file.
    # Arrange
    _pin(BUNDLE_MIN)
    response = client.get(f"/api/pdf?doc_type={doc_type}")
    import json

    # Act
    body = json.loads(response.content)
    # Assert
    assert doc_type in body["error"]


@pytest.mark.parametrize(
    ("doc_type", "message"),
    [
        ("supplementary", "supplementary.pdf not found in bundle"),
        ("revision", "not part of a live-paper bundle"),
    ],
)
def test_api_pdf_404s_a_document_the_bundle_does_not_carry(
    client, env_snapshot, doc_type, message
):
    # Arrange: bundle-min has no supplement; no bundle has a revision.
    _pin(BUNDLE_MIN)
    response = client.get(f"/api/pdf?doc_type={doc_type}")
    # Act
    body = (response.status_code, response.json()["error"])
    # Assert
    assert (body[0], message in body[1]) == (404, True)


def test_api_pdf_serves_the_supplement_when_the_bundle_carries_one(
    client, env_snapshot, tmp_path
):
    # Arrange
    from ..._two_pdf_bundle import write_two_pdf_bundle

    root = write_two_pdf_bundle(tmp_path / "bundle")
    _pin(root)
    # Act
    response = client.get("/api/pdf?doc_type=supplementary")
    # Assert
    assert (response.status_code, b"".join(response.streaming_content)) == (
        200,
        (root / "supplementary.pdf").read_bytes(),
    )


def test_api_pdf_unknown_doc_type_400(client, env_snapshot):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    response = client.get("/api/pdf?doc_type=appendix")
    # Assert
    assert response.status_code == 400


# ──────────────────────────────────────────────────────────────────
# HANDLERS registration + dispatcher integration
# ──────────────────────────────────────────────────────────────────


def test_api_pdf_handler_is_registered():
    # Arrange
    from scitex_live_paper._django.handlers import HANDLERS, handle_pdf

    # Act
    # Assert
    assert HANDLERS["api/pdf"] is handle_pdf


def test_api_pdf_dispatcher_routes_pass_through_fileresponse(client, env_snapshot):
    # HttpResponse) into JsonResponse. Regression check on PR #22's
    # loud-return fix: HttpResponse instances pass through untouched.
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    response = client.get("/api/pdf")
    # Assert
    assert response["Content-Type"].startswith("application/pdf")
    # If the dispatcher re-wrapped, content-type would be application/json.


# ──────────────────────────────────────────────────────────────────
# Bundle-context aware: BundleContext.source wins over env (PR #27 path)
# ──────────────────────────────────────────────────────────────────


def test_api_pdf_through_mount_resolver_uses_context_bundle(env_snapshot):
    # arrange — env points at bundle-min, resolver points at bundle-accepted
    from django.test import RequestFactory
    from scitex_live_paper import (
        BundleContext,
        BundleSource,
        mount,
    )

    _pin(BUNDLE_MIN)

    def resolver(request, **kw):
        return BundleContext(source=BundleSource.from_directory(BUNDLE_ACCEPTED))

    patterns, _ = mount(resolver)
    dispatch = next(p.callback for p in patterns if p.name == "api_dispatch")

    rf = RequestFactory()

    # act
    response = dispatch(rf.get("/api/pdf"), endpoint="api/pdf")

    # assert — accepted bundle has its own manuscript bytes
    expected = (BUNDLE_ACCEPTED / "manuscript.pdf").read_bytes()
    body = b"".join(response.streaming_content)
    assert body == expected


# ──────────────────────────────────────────────────────────────────
# viewer.html / viewer_embed.html load JS as module
# ──────────────────────────────────────────────────────────────────


def test_viewer_template_loads_viewer_js_as_module__assert_type_module_in_body(
    client, env_snapshot
):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    body = client.get("/").content.decode("utf-8")
    # Assert
    assert 'type="module"' in body


def test_viewer_template_loads_viewer_js_as_module__assert_live_paper_js_viewer_js_i(
    client, env_snapshot
):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    body = client.get("/").content.decode("utf-8")
    # Assert
    assert "live_paper/js/viewer-entry.js" in body


def test_embed_template_loads_viewer_js_as_module__assert_type_module_in_body_2(
    client, env_snapshot
):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    body = client.get("/?embed=1").content.decode("utf-8")
    # Assert
    assert 'type="module"' in body


def test_embed_template_loads_viewer_js_as_module__assert_live_paper_js_viewer_js_i_2(
    client, env_snapshot
):
    # Arrange
    _pin(BUNDLE_MIN)
    # Act
    body = client.get("/?embed=1").content.decode("utf-8")
    # Assert
    assert "live_paper/js/viewer-entry.js" in body


# ──────────────────────────────────────────────────────────────────
# viewer.js asset — present, defines PDFViewer, no CDN
# ──────────────────────────────────────────────────────────────────


def _viewer_js_bundle() -> str:
    """Concatenated text of every JS module under live_paper/js/.

    After the module split, viewer logic lives in viewer.js
    (orchestrator) + pdf-viewer.js + claims-sidebar.js +
    reverify-all.js + _utils.js. Tests read the bundle so the
    string-presence assertions stay terse.
    """
    import scitex_live_paper

    pkg_root = Path(scitex_live_paper.__file__).resolve().parent
    js_dir = pkg_root / "_django" / "static" / "live_paper" / "js"
    return "\n".join(
        (js_dir / name).read_text(encoding="utf-8")
        for name in (
            "viewer.js",
            "pdf-viewer.js",
            "claims-sidebar.js",
            "reverify-all.js",
            "_utils.js",
        )
    )


def test_viewer_js_defines_pdfviewer_class():
    # Arrange
    # Act
    text = _viewer_js_bundle()
    # Assert
    assert "class PDFViewer" in text


def test_viewer_js_uses_vendored_pdfjs():
    # Arrange
    # Act
    text = _viewer_js_bundle()
    # Assert — vendored relative import, same vendoring contract as PR #19
    assert "pdf.min.mjs" in text


def test_viewer_js_uses_no_cdn_pdfjs():
    # Arrange
    # Act
    text = _viewer_js_bundle()
    # Assert — one assertion per loop iteration: no CDN host survives
    for marker in ("cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com"):
        assert marker not in text


def test_viewer_js_calls_api_pdf_endpoint():
    # Arrange
    # Act
    text = _viewer_js_bundle()
    # Assert
    assert '"pdf?doc_type="' in text


def test_pdfjs_assets_shipped_in_django_static_tree__assert_pdfjs_dir_is_dir():
    # Arrange
    import scitex_live_paper

    # Act
    pkg_root = Path(scitex_live_paper.__file__).resolve().parent
    pdfjs_dir = pkg_root / "_django" / "static" / "live_paper" / "pdfjs"
    # Assert
    assert pdfjs_dir.is_dir()


def test_pdfjs_assets_shipped_in_django_static_tree__assert_pdfjs_dir_pdf_min_mjs_is():
    # Arrange
    import scitex_live_paper

    # Act
    pkg_root = Path(scitex_live_paper.__file__).resolve().parent
    pdfjs_dir = pkg_root / "_django" / "static" / "live_paper" / "pdfjs"
    # Assert
    assert (pdfjs_dir / "pdf.min.mjs").is_file()


def test_pdfjs_assets_shipped_in_django_static_tree__assert_pdfjs_dir_pdf_worker_min():
    # Arrange
    import scitex_live_paper

    # Act
    pkg_root = Path(scitex_live_paper.__file__).resolve().parent
    pdfjs_dir = pkg_root / "_django" / "static" / "live_paper" / "pdfjs"
    # Assert
    assert (pdfjs_dir / "pdf.worker.min.mjs").is_file()


# ──────────────────────────────────────────────────────────────────
# Caching — the reader requests one stable URL; a content ETag lets
# the browser keep the PDF and revalidate it instead of re-downloading.
# ──────────────────────────────────────────────────────────────────


def test_api_pdf_etag_is_the_manuscript_sha256(client, env_snapshot):
    # Arrange
    import hashlib

    _pin(BUNDLE_MIN)
    expected = hashlib.sha256((BUNDLE_MIN / "manuscript.pdf").read_bytes()).hexdigest()
    # Act
    response = client.get("/api/pdf")
    # Assert
    assert (response["ETag"], response["Cache-Control"]) == (
        f'"{expected}"',
        "private, no-cache",
    )


def test_api_pdf_revalidation_with_matching_etag_is_304(client, env_snapshot):
    # Arrange
    _pin(BUNDLE_MIN)
    etag = client.get("/api/pdf")["ETag"]
    # Act
    response = client.get("/api/pdf", HTTP_IF_NONE_MATCH=etag)
    # Assert
    assert (response.status_code, response.content) == (304, b"")


def test_reader_requests_the_pdf_without_a_cache_busting_timestamp():
    # Arrange
    import scitex_live_paper

    js = (
        Path(scitex_live_paper.__file__).resolve().parent
        / "_django/static/live_paper/js"
    )
    # Act
    source = (js / "pdf-viewer.js").read_text(encoding="utf-8")
    # Assert
    assert "Date.now()" not in source
