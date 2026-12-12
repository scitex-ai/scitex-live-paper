from types import SimpleNamespace

import pymupdf
from scitex_live_paper.coverage import _needs_tables, coverage_key, scan_coverage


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


def _claimed(page, *texts, kind="value"):
    """Claims printed at each of *texts* on *page* (PDF points, bottom-left)."""
    to_pdf = ~page.transformation_matrix
    return [
        SimpleNamespace(
            claim_type=kind,
            extras={"anchor": {"page": page.number + 1, "bbox": list(rect * to_pdf)}},
        )
        for text in texts
        for rect in page.search_for(text)
    ]


def test_tables_are_looked_for_only_where_they_can_change_the_result():
    # Arrange: covered numbers, an uncovered one, a not-a-claim one, a caption.
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 100), "We measured 42 and 17 across the cohort.")
        claims = _claimed(page, "42", "17")
        anchors = [(c.claim_type, tuple(c.extras["anchor"]["bbox"])) for c in claims]
        covered = [("number", "42", page.search_for("42")[0])]
        uncovered = [("number", "91", pymupdf.Rect(300, 300, 312, 310))]
        caption = [("table", "Table 2. Results", pymupdf.Rect(72, 400, 200, 410))]
        marked = [
            {"page": 1, "bbox": list(uncovered[0][2] * ~page.transformation_matrix)}
        ]
        region = [tuple(marked[0]["bbox"])]

        # Act
        needed = [
            _needs_tables(candidates, page, pymupdf, anchors, unclaimed)
            for candidates, unclaimed in (
                (covered, []),
                (covered + uncovered, []),
                (covered + uncovered, region),
                (covered + caption, []),
            )
        ]

    # Assert
    assert needed == [False, True, False, True]


def test_a_fully_claimed_page_and_an_open_number_scan_as_before():
    # Arrange: page 1 has every number claimed; page 2 has one that is not.
    with pymupdf.open() as pdf:
        first = pdf.new_page()
        first.insert_text((72, 100), "Accuracy reached 81.5 and recall 77.2 overall.")
        claims = _claimed(first, "81.5", "77.2")
        second = pdf.new_page()
        second.insert_text((72, 100), "A further 63 subjects were excluded later.")
        manuscript = pdf.tobytes()

    # Act
    result = scan_coverage(manuscript, claims)

    # Assert
    found = [(item["kind"], item["page"], item["label"]) for item in result["findings"]]
    assert (result["state"], found) == ("complete", [("number", 2, "63")])


def test_the_cache_key_follows_every_scan_input():
    # Arrange
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 100), "We measured 42 and 17 across the cohort.")
        claims = _claimed(page, "42")
        manuscript = pdf.tobytes()
        moved = _claimed(page, "17")
    citations = [{"cite_key": "smith2020"}]
    legend = {"statuses": [{"label": "verified", "meaning": "recomputed and equal"}]}
    noclaim = [{"page": 1, "bbox": [0, 0, 10, 10]}]

    # Act
    base = coverage_key(manuscript, claims)
    keys = {
        "same": coverage_key(manuscript, list(claims)),
        "pdf": coverage_key(manuscript + b"\n", claims),
        "claims": coverage_key(manuscript, moved),
        "citations": coverage_key(manuscript, claims, citations),
        "legend": coverage_key(manuscript, claims, legend=legend),
        "noclaim": coverage_key(manuscript, claims, noclaim=noclaim),
    }

    # Assert: the same inputs give the same key; any change gives a new one.
    assert {name: key == base for name, key in keys.items()} == {
        "same": True,
        "pdf": False,
        "claims": False,
        "citations": False,
        "legend": False,
        "noclaim": False,
    }
