"""A number or citation in the served PDF can preview its source."""

from __future__ import annotations

import hashlib
import json

import pymupdf
import pytest

from .test_evidence_pages import evidence_host  # noqa: F401
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader

NUMBER = '.lp-rich-overlay[data-overlay-id="value"]'
CITATION = 'a[data-citation-key="shade"]'
PREVIEW = ".lp-compact-preview"
DETAIL = "#lp-selection-panel .lp-claim-detail"
REFERENCE = "N. Mori. Shade and leaf temperature."


@pytest.fixture
def source_paper(evidence_host):  # noqa: F811
    root = evidence_host.roots["alice"]
    pdf_path = root / "manuscript.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((100, 240), "Leaf temperature fell by 5 degrees [1].")
        page.insert_text((100, 420), REFERENCE)
        citation = page.search_for("[1]")[0]
        rect = citation * ~page.transformation_matrix
        dests = f"<< /Names [(cite.shade) [{page.xref} 0 R /XYZ 100 422 null]] >>"
        pdf.xref_set_key(pdf.pdf_catalog(), "Names", f"<< /Dests {dests} >>")
        link = pdf.get_new_xref()
        pdf.update_object(
            link,
            f"<< /Type /Annot /Subtype /Link /Rect [{rect.x0} {rect.y0} {rect.x1} {rect.y1}] "
            "/Dest (cite.shade) >>",
        )
        pdf.xref_set_key(page.xref, "Annots", f"[{link} 0 R]")
        number = page.search_for("5")[0] * ~page.transformation_matrix
        pdf.save(pdf_path)
    (root / "pdf-anchors.json").write_text(
        json.dumps(
            {
                "pdf_sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
                "anchors": {"value": {"page": 1, "bbox": list(number)}},
            }
        )
    )
    registry = root / "claims.json"
    data = json.loads(registry.read_text())
    data["claims"] = [
        {
            "claim_id": "value",
            "claim_type": "value",
            "claim_value": 5,
            "file_path": "paper.tex",
            "source_file": "results/shade.csv",
        }
    ]
    data["citations"] = [
        {
            "claim_id": "ref-shade",
            "claim_type": "citation",
            "cite_key": "shade",
            "reference": REFERENCE,
            "status": "verified",
        }
    ]
    registry.write_text(json.dumps(data))


@pytest.mark.parametrize(
    ("selector", "source", "detail_key", "detail_value"),
    [
        (NUMBER, "shade.csv", "data-claim-id", "value"),
        (CITATION, REFERENCE, "data-citation-key", "shade"),
    ],
    ids=["number", "citation"],
)
def test_hover_preview_stays_under_pointer_and_closes_on_exit(
    mounted_browser,  # noqa: F811
    source_paper,
    selector,
    source,
    detail_key,
    detail_value,
):
    # Arrange
    with _reader(mounted_browser, width=1280, height=800) as page:
        mark = page.locator(selector)
        popup = page.locator(PREVIEW)
        mark.scroll_into_view_if_needed()
        page.wait_for_timeout(150)
        page.clock.install()

        # Act
        mark.hover()
        page.clock.fast_forward(190)
        immediate = popup.is_visible()
        page.clock.fast_forward(110)
        popup.get_by_text(source, exact=True).wait_for()
        popup.hover()
        page.clock.fast_forward(500)
        over_popup = popup.is_visible()
        page.mouse.move(1, 1)
        page.clock.fast_forward(500)

        after_exit = popup.is_visible()
        detail = page.locator(DETAIL)
        opened_by_hover = detail.count()
        mark.click()
        page.mouse.move(1, 1)
        page.clock.fast_forward(500)
        detail.wait_for()

        # Assert
        assert (
            immediate,
            over_popup,
            after_exit,
            opened_by_hover,
            detail.get_attribute(detail_key),
            popup.count(),
        ) == (False, True, False, 0, detail_value, 0)


def test_tab_previews_and_enter_opens_the_number_details(mounted_browser, source_paper):  # noqa: F811
    # Arrange
    with _reader(mounted_browser, width=1280, height=800) as page:
        mark = page.locator(NUMBER)
        mark.evaluate("""mark => {
            const before = document.createElement('button');
            mark.before(before);
            mark.after(document.createElement('button'));
            before.focus();
        }""")
        popup = page.locator(PREVIEW)

        # Act
        page.keyboard.press("Tab")
        popup.get_by_text("shade.csv", exact=True).wait_for()
        page.keyboard.press("Tab")
        popup.wait_for(state="detached")
        page.keyboard.press("Shift+Tab")
        popup.wait_for()
        page.keyboard.press("Enter")
        detail = page.locator(DETAIL)
        detail.wait_for()
        page.mouse.move(1, 1)

        # Assert
        assert (detail.get_attribute("data-claim-id"), popup.count()) == ("value", 0)


def test_touch_opens_number_details_without_a_preview(mounted_browser, source_paper):  # noqa: F811
    # Arrange
    with _reader(
        mounted_browser, width=390, height=844, has_touch=True, is_mobile=True
    ) as page:
        mark = page.locator(NUMBER)
        popup = page.locator(PREVIEW)

        # Act
        mark.tap()
        detail = page.locator(DETAIL)
        detail.wait_for()
        page.wait_for_timeout(300)

        # Assert
        assert (detail.get_attribute("data-claim-id"), popup.count()) == ("value", 0)


# EOF
