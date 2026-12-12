"""The coverage scan sets aside front matter, conventions and superscripts.

A two-page synthetic manuscript holds the numbers a journal submission prints
around its results: an affiliation block with street numbers and postcodes, a
word-count line, the confidence level of an interval (also split over a line
break), an exponent and a footnote marker set small and raised, and a
bibliography followed by back matter. Only the hand-typed results are
reported, including the ones in the body text that names an institution and in
the back matter after the bibliography.
"""

import pymupdf
from scitex_live_paper.coverage import scan_coverage


def _line(page, y, text, *, font="helv", size=10, x=72):
    page.insert_text((x, y), text, fontname=font, fontsize=size)
    return x + pymupdf.get_text_length(text, fontname=font, fontsize=size)


def _superscript(page, x, y, text):
    page.insert_text((x + 0.5, y - 4), text, fontname="helv", fontsize=6)


def _manuscript():
    pdf = pymupdf.open()
    page = pdf.new_page(width=612, height=792)
    _line(page, 80, "A Synthetic Study", font="hebo", size=14)
    _line(page, 110, "a Department of Testing, University of Examples, 12 Main Street,")
    _line(page, 124, "Springfield 4021, Country")
    _line(page, 138, "b Institute for Samples, 7-3 Hill Road, Town, 100-0001, Country")
    _line(page, 180, "Abstract", font="hebo", size=12)
    _line(page, 200, "We measured an accuracy of 87.5 on the held-out set of samples.")
    _line(
        page, 216, "The mean effect was 0.41 (95% CI not reported here) in this cohort."
    )
    _line(page, 232, "The pooled estimate was 0.37 (95%")
    _line(page, 248, "CI omitted) and the bootstrap gave a 90% credible interval too.")
    _line(
        page,
        264,
        "This article has 6 figures, 4 tables and 4,321 words in the main text.",
    )
    _line(page, 280, "We enrolled 23 patients from the Department of Neurology here.")
    end = _line(page, 296, "The solver stopped at a tolerance of 10")
    _superscript(page, end, 296, "-6")
    end = _line(page, 312, "Recordings were made at night")
    _superscript(page, end, 312, "1")
    _line(page, 312, " and lasted 14 hours each.", x=end + 6)

    page = pdf.new_page(width=612, height=792)
    _line(page, 80, "References", font="hebo", size=12)
    _line(page, 100, "[1] Smith J. A study. Nature 12:34-56, 2020.")
    _line(page, 116, "[2] Lee K. Another study. Science 7:89-90, 2021.")
    _line(page, 150, "Tables", font="hebo", size=12)
    _line(page, 170, "The responder rate was 61% in the second cohort of the trial.")
    return pdf.tobytes()


def test_only_the_results_are_reported():
    # Arrange
    manuscript = _manuscript()

    # Act
    result = scan_coverage(manuscript, [])

    # Assert
    findings = [(item["page"], item["label"]) for item in result["findings"]]
    assert (result["state"], findings) == (
        "complete",
        [
            (1, "87.5"),
            (1, "0.41"),
            (1, "0.37"),
            (1, "23"),
            (1, "10"),
            (1, "14"),
            (2, "61%"),
        ],
    )


def test_without_a_body_heading_front_matter_is_the_first_page():
    # Arrange
    pdf = pymupdf.open()
    page = pdf.new_page(width=612, height=792)
    _line(page, 110, "a Department of Testing, University of Examples, 12 Main Street")
    page = pdf.new_page(width=612, height=792)
    _line(page, 110, "Our University of Examples cohort had 31 participants in total.")

    # Act
    result = scan_coverage(pdf.tobytes(), [])

    # Assert
    assert [(item["page"], item["label"]) for item in result["findings"]] == [(2, "31")]
