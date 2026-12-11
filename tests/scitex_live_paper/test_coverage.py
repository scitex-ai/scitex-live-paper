from types import SimpleNamespace

import pymupdf

from scitex_live_paper.coverage import scan_coverage


def test_coverage_distinguishes_unregistered_items_from_anchored_claims():
    # A citation marker is a label, not a value: with no citation register it is
    # never reported (registered citations are checked by key, from the links).
    # Arrange
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 12), "2026")
        page.insert_text((72, 82), "Registered 42, observed 42 and 15%; see [7].")
        page.insert_text((72, 120), "Table 2. Results")
        page.insert_text((72, 380), "Figure 1. Overview")
        page.insert_text((72, 550), "References")
        page.insert_text((72, 580), "[7] Example (2024)")
        image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 96, 96), False)
        image.clear_with(150)
        registered_picture = pymupdf.Rect(72, 270, 220, 365)
        page.insert_image(registered_picture, pixmap=image)
        page.insert_image(pymupdf.Rect(225, 150, 375, 250), pixmap=image)
        to_pdf = ~page.transformation_matrix
        registered_number = page.search_for("42")[0]
        claims = [
            SimpleNamespace(
                claim_type=kind,
                extras={"anchor": {"page": 1, "bbox": list(rect * to_pdf)}},
            )
            for kind, rect in (
                ("statistic", registered_number),
                ("figure", registered_picture),
            )
        ]
        manuscript = pdf.tobytes()

    # Act
    result = scan_coverage(manuscript, claims)

    # Assert
    findings = {(item["kind"], item["label"]) for item in result["findings"]}
    assert (result["state"], result["pages_checked"], findings) == (
        "complete",
        1,
        {
            ("number", "42"),
            ("number", "15%"),
            ("table", "Table 2. Results"),
            ("figure", "Figure image"),
        },
    )


def test_coverage_reports_unavailable_for_an_unreadable_pdf():
    # Arrange
    unreadable_pdf = b"invalid"

    # Act
    result = scan_coverage(unreadable_pdf, [])

    # Assert
    assert result == {"state": "unavailable", "findings": []}
