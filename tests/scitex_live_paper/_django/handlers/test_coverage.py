"""``api/claim-coverage`` scans the host-selected bundle once per version.

The scan reads every page (seconds for a long manuscript) and the reader asks
for it on every load, so its result is kept in the host's Django cache under a
digest of everything it reads: a repeat load is a cache read, and a changed
claim list is scanned again. A real bundle on disk and real requests.
"""

import json
import threading

import pymupdf
import pytest

pytest.importorskip("django")

from django.core.cache import cache
from django.test import RequestFactory
from django.utils.translation import override
from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django.handlers.coverage import cache_key, coverage_inputs
from scitex_live_paper._django.views import api_dispatch
from scitex_live_paper.bundle import load
from scitex_sdk import turns


def _bundle(root):
    root.mkdir()
    (root / "claims.json").write_text("[]")
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 80), "The sample contains 91 records.")
        pdf.save(root / "manuscript.pdf")
    return root


def _coverage(root):
    request = RequestFactory().get("/api/claim-coverage", {"working_dir": "/tmp"})
    request.live_paper_context = BundleContext(source=BundleSource.from_directory(root))
    response = api_dispatch(request, "api/claim-coverage")
    return response, json.loads(response.content)


def _key(root):
    return cache_key(coverage_inputs(load(root)))


def test_coverage_scans_the_bundle_selected_by_the_host(tmp_path):
    # Arrange
    root = _bundle(tmp_path / "authorized-bundle")
    cache.clear()

    # Act
    response, result = _coverage(root)

    # Assert
    findings = [(item["kind"], item["label"]) for item in result["findings"]]
    assert (
        response.status_code,
        response["Cache-Control"],
        result["state"],
        findings,
    ) == (200, "private, no-store", "complete", [("number", "91")])


def test_a_repeat_load_reads_the_scan_from_the_cache(tmp_path):
    # Arrange: a first load scans; a marker then replaces the stored result.
    root = _bundle(tmp_path / "bundle")
    cache.clear()
    _coverage(root)
    stored = cache.get(_key(root))
    cache.set(_key(root), {"state": "complete", "findings": [], "marker": 1})

    # Act
    _, again = _coverage(root)

    # Assert: the first scan was stored, and the repeat load read it back.
    assert (stored["findings"][0]["label"], again.get("marker")) == ("91", 1)


def test_a_changed_manuscript_is_scanned_again(tmp_path):
    # Arrange: a cached result, then the PDF is rebuilt with another value.
    root = _bundle(tmp_path / "bundle")
    cache.clear()
    _coverage(root)
    cache.set(_key(root), {"state": "complete", "findings": [], "marker": 1})
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 80), "The sample contains 57 records.")
        pdf.save(root / "manuscript.pdf")

    # Act
    _, rescanned = _coverage(root)

    # Assert
    labels = [item["label"] for item in rescanned["findings"]]
    assert (rescanned.get("marker"), labels) == (None, ["57"])


@pytest.fixture
def turn_taken():
    """Another thread has the turn for PDFs, and nobody waits long for it."""
    taken, over = threading.Event(), threading.Event()

    def hold():
        with turns.pdf(wait=60):
            taken.set()
            over.wait(60)

    thread = threading.Thread(target=hold)
    thread.start()
    assert taken.wait(60)
    before, turns.MAX_WAIT_SECONDS = turns.MAX_WAIT_SECONDS, 0.05
    yield
    turns.MAX_WAIT_SECONDS = before
    over.set()
    thread.join(60)


@pytest.mark.parametrize(
    "language, words", [("en", "try again"), ("ja", "もう一度お試しください")]
)
def test_while_others_read_pdfs_the_person_gets_a_sentence(
    tmp_path, turn_taken, language, words
):
    # Arrange
    root = _bundle(tmp_path / "bundle")
    cache.clear()

    # Act
    with override(language):
        response, body = _coverage(root)

    # Assert: not an error of the server, and nothing was kept in the cache.
    assert (
        response.status_code,
        body["code"],
        words in body["error"],
        cache.get(_key(root)),
    ) == (503, "pdf_busy", True, None)
