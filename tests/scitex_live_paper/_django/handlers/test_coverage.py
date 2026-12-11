import json

import pymupdf
import pytest

pytest.importorskip("django")

from django.test import RequestFactory

from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django.views import api_dispatch


def test_coverage_scans_the_bundle_selected_by_the_host(tmp_path):
    # Arrange
    root = tmp_path / "authorized-bundle"
    root.mkdir()
    (root / "claims.json").write_text("[]")
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 80), "The sample contains 91 records.")
        pdf.save(root / "manuscript.pdf")
    request = RequestFactory().get("/api/claim-coverage", {"working_dir": "/tmp"})
    request.live_paper_context = BundleContext(source=BundleSource.from_directory(root))

    # Act
    response = api_dispatch(request, "api/claim-coverage")

    # Assert
    result = json.loads(response.content)
    findings = [(item["kind"], item["label"]) for item in result["findings"]]
    assert (
        response.status_code,
        response["Cache-Control"],
        result["state"],
        findings,
    ) == (200, "private, no-store", "complete", [("number", "91")])
