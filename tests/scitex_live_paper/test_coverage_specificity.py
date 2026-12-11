"""The coverage scan reports values, not the page's labels and furniture.

One three-page manuscript holds every kind of number a typeset paper prints
that is not a result: line numbers, page numbers and a running header,
section, list, equation, figure, table and box numbers, citation markers,
dates and years, version strings, identifiers, code, URLs and DOIs, linked
cross-references and the provenance legend with its credit line. It also
holds a registered value printed twice and one hand-typed result. Only the
hand-typed result may be reported.
"""

from types import SimpleNamespace

import pymupdf
from scitex_live_paper.coverage import scan_coverage

LEGEND = {
    "statuses": [
        {
            "status": "verified",
            "label": "verified — matches its source; the analysis behind it still checks out.",
            "meaning": "matches its source; the analysis behind it still checks out.",
        },
        {
            "status": "suspect",
            "label": "suspect — not confirmed: never checked, or its analysis trail is broken.",
            "meaning": "not confirmed: never checked, or its analysis trail is broken.",
        },
    ],
    "attribution": {"text": "Provenance marks provided by SciTeX Clew v0.51.1"},
}

PAGES = [
    [
        ("hebo", "1. Introduction"),
        (
            "helv",
            "We registered 42 runs and measured an accuracy of 87.5 on the held-out set.",
        ),
        (
            "helv",
            "As shown in Section 3.1 and Figure 2, see also Eq. (4) and Tables 1 and 2.",
        ),
        (
            "helv",
            "Prior work reported a similar effect [7, 8] (Smith et al., 2020; Lee 2021).",
        ),
        (
            "helv",
            "Samples were collected on March 3, 2021 and again on 2024-05-01 in clinics.",
        ),
        (
            "helv",
            "We used scitex v0.46.0 and the 3.12.13 interpreter throughout this work.",
        ),
        (
            "helv",
            "Identifiers such as E2-1 and SHA-256 name things and are never values.",
        ),
        (
            "helv",
            "The archive is at https://example.org/r/2023 and doi:10.1038/533452a too.",
        ),
        (
            "helv",
            "The appendix gives details in part 5 of the supplementary material here.",
        ),
        (
            "helv",
            "The model is the sum of both terms below, written as one equation here:",
        ),
        (
            "helv",
            "y = a + b                                                        (3)",
        ),
        (
            "helv",
            "2) A second list item that continues the enumeration with more words.",
        ),
    ],
    [
        (
            "helv",
            "Results of the confirmatory analysis, which repeat the registered 42 runs.",
        ),
        ("helv", "The pruned graph is verified per claim in experiment E5-"),
        ("helv", "2, which measures verification time against the size of the graph."),
        (
            "helv",
            "Configuration is read by the following call, set in a monospaced font:",
        ),
        ("cour", "run(n_iter=500, seed=1234)"),
        (
            "helv",
            "Details of the evaluation follow the plan described in this section here.",
        ),
    ],
    [
        (
            "helv",
            "Discussion of the findings and their limits for the wider community here.",
        ),
        (
            "helv",
            "The main limitation is the small number of projects in the evaluation.",
        ),
        ("helv", "References"),
        (
            "helv",
            "[1] Smith J, Lee K. A study. Nature 12:34-56, 2020. doi:10.1/x 895 citations.",
        ),
    ],
]


def _write_page(pdf, number, lines):
    page = pdf.new_page(width=612, height=792)
    page.insert_text((240, 40), f"Preprint, page {number} of {len(PAGES)}", fontsize=8)
    page.insert_text((300, 750), str(number), fontsize=10)
    y = 100
    for index, (font, text) in enumerate(lines, start=1):
        page.insert_text((100, y), text, fontname=font, fontsize=10)
        page.insert_text((82, y), str((number - 1) * 20 + index), fontsize=6)
        y += 16
    return page, y


def _manuscript():
    pdf = pymupdf.open()
    claims = []
    for number, lines in enumerate(PAGES, start=1):
        page, y = _write_page(pdf, number, lines)
        if number == 1:
            # the provenance legend: a framed box, then the credit line
            top = y + 10
            page.insert_text(
                (110, top + 16), "Provenance marks", fontname="hebo", fontsize=10
            )
            page.insert_text(
                (110, top + 32),
                "verified – matches its source; the analysis behind it still checks out.",
                fontsize=9,
            )
            page.insert_text(
                (110, top + 48),
                "suspect – not confirmed: never checked, or its analysis trail is broken.",
                fontsize=9,
            )
            page.insert_text(
                (110, top + 64),
                "This manuscript has 93 claims, 93 verified.",
                fontsize=9,
            )
            page.draw_rect(pymupdf.Rect(104, top, 508, top + 72))
            page.insert_text(
                (300, top + 86),
                "Provenance marks provided by SciTeX Clew v0.51.1",
                fontsize=7,
            )
            # a linked cross-reference: the number "5" points into the paper
            target = page.search_for("part 5")[0]
            five = pymupdf.Rect(target.x1 - 6, target.y0, target.x1, target.y1)
            page.insert_link({"kind": pymupdf.LINK_GOTO, "from": five, "page": 0})
        claims += [
            {"page": number, "bbox": list(rect * ~page.transformation_matrix)}
            for rect in page.search_for("registered 42")
        ]
    # One claim, printed twice: its anchor and both occurrences, as a writer records.
    registered = [
        {
            "page": item["page"],
            "bbox": [
                item["bbox"][2] - 11,
                item["bbox"][1],
                item["bbox"][2],
                item["bbox"][3],
            ],
        }
        for item in claims
    ]
    claim = SimpleNamespace(
        claim_type="value",
        extras={"anchor": {**registered[0], "occurrences": registered}},
    )
    return pdf.tobytes(), [claim]


def test_coverage_reports_only_the_hand_typed_result():
    # Arrange
    manuscript, claims = _manuscript()

    # Act
    result = scan_coverage(manuscript, claims, legend=LEGEND)

    # Assert
    findings = [
        (item["kind"], item["page"], item["label"]) for item in result["findings"]
    ]
    assert (result["state"], findings) == ("complete", [("number", 1, "87.5")])


def test_without_the_registered_claim_both_printings_are_reported():
    # Arrange
    manuscript, _ = _manuscript()

    # Act
    result = scan_coverage(manuscript, [], legend=LEGEND)

    # Assert
    findings = sorted((item["page"], item["label"]) for item in result["findings"])
    assert findings == [(1, "42"), (1, "87.5"), (2, "42")]
