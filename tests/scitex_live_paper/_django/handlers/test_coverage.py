import json

import pymupdf
from django.test import RequestFactory

from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django.views import api_dispatch


def test_coverage_scans_the_bundle_selected_by_the_host(tmp_path):
    root = tmp_path / "authorized-bundle"
    root.mkdir()
    (root / "claims.json").write_text("[]")
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 80), "The sample contains 91 records.")
        pdf.save(root / "manuscript.pdf")
    request = RequestFactory().get("/api/claim-coverage", {"working_dir": "/tmp"})
    request.live_paper_context = BundleContext(source=BundleSource.from_directory(root))

    response = api_dispatch(request, "api/claim-coverage")

    assert response.status_code == 200
    assert response["Cache-Control"] == "private, no-store"
    result = json.loads(response.content)
    assert result["state"] == "complete"
    assert [(item["kind"], item["label"]) for item in result["findings"]] == [
        ("number", "91"),
    ]
