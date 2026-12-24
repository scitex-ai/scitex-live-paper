"""The coverage scan reads a dark PDF whole and leaves section and page numbers out.

A synthetic two-page paper as scitex-writer prints it: a page background, the
legend of the marks in a box on page 1, section numbers set far from their bold
titles (a PDF reader returns them as lines of their own), and page numbers, which
two pages are too few to recognise by repetition.
"""

import pymupdf
import pytest
from scitex_live_paper.coverage import scan_coverage

LEGEND = {
    "statuses": [
        {"label": "verified: matches its source and the run is unchanged"},
        {"label": "suspect: not confirmed, never checked or a broken trail"},
    ]
}


def _write(page, y, text, *, x=72, bold=False, size=10):
    page.insert_text((x, y), text, fontname="hebo" if bold else "helv", fontsize=size)


def _section(page, y, number, title):
    _write(page, y, number, bold=True, size=12)
    _write(page, y, title, x=102, bold=True, size=12)


def _paper():
    pdf = pymupdf.open()
    for number in (1, 2):
        page = pdf.new_page(width=612, height=792)
        page.draw_rect(page.rect, color=None, fill=(0.8, 0.8, 0.8))
        _write(page, 700, str(number), x=303)
    first, second = pdf[0], pdf[1]
    _write(first, 80, "Abstract", bold=True, size=12)
    _write(first, 100, "Leaves were 31.9 mm long in shade and shorter in full sun here.")
    first.draw_rect(pymupdf.Rect(70, 150, 500, 230))
    for row, status in enumerate(LEGEND["statuses"]):
        _write(first, 175 + 25 * row, status["label"], x=80)
    _write(first, 218, "The box names 3 levels.", x=80)
    _section(second, 80, "1", "Methods")
    _write(second, 100, "We grew the plants for a time and measured every leaf by hand.")
    _section(second, 140, "2.1", "Results")
    _write(second, 160, "The difference between the two groups of plants was 8.3 mm.")
    _write(second, 176, "The last line of the text is as long as the others on the page.")
    return pdf.tobytes()


@pytest.fixture(scope="module")
def numbers():
    findings = scan_coverage(_paper(), [], legend=LEGEND)["findings"]
    return [(finding["page"], finding["label"]) for finding in findings]


def test_a_page_background_is_not_the_legends_box(numbers):
    # Arrange
    in_the_abstract = (1, "31.9")
    # Act
    reported = in_the_abstract in numbers
    # Assert
    assert reported


def test_only_the_measured_numbers_are_reported(numbers):
    # Arrange: neither 1 and 2.1 (sections), 1 and 2 (pages) nor the legend's 3.
    measured = [(1, "31.9"), (2, "8.3")]
    # Act
    reported = sorted(numbers)
    # Assert
    assert reported == measured


def test_a_number_alone_near_text_is_still_reported():
    # Arrange: the last cell of a plain column, close to the line above it.
    pdf = pymupdf.open()
    page = pdf.new_page(width=612, height=792)
    _write(page, 690, "Plants measured")
    _write(page, 702, "40")
    # Act
    findings = scan_coverage(pdf.tobytes(), [])["findings"]
    # Assert
    assert [finding["label"] for finding in findings] == ["40"]
