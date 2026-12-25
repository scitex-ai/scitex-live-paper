"""A press opens the number under it, also between close lines (no mocks).

At phone width the lines of a paper are about 9 px apart, less than a mark's
enlarged press area, and the boxes of two lines overlap a little. Numbers stand
in three neighbouring lines here, two side by side; the middle of every mark
must belong to that mark, with a finger and with a mouse.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader

TOUCH = {"has_touch": True, "is_mobile": True}
SCREENS = [(390, TOUCH), (390, {}), (430, TOUCH), (430, {})]

#: PDF points, origin at the bottom left; about 0.6 px per point at 390 px.
PLACES = {
    "upper": [120, 500, 150, 517],
    "lower": [125, 485, 160, 502],
    "beside": [164, 485, 190, 502],
    "lowest": [130, 470, 180, 487],
    "alone": [120, 300, 150, 312],
}

#: A sentence of two lines, and a number in it that the paper also gives earlier:
#: the marks of such a number are drawn before the sentence and its lines.
LINES = [[150, 397, 400, 412], [110, 380, 300, 397]]
INSIDE = {
    "sentence": {"bbox": [110, 380, 400, 412], "rects": [{"page": 1, "bbox": b} for b in LINES]},
    "number": {
        "bbox": [300, 600, 320, 612],
        "occurrences": [{"page": 1, "bbox": b} for b in ([300, 600, 320, 612], [140, 382, 160, 394])],
    },
}

#: Every mark, with the mark that a press on its middle reaches.
REACHED = """() => [
  ...document.querySelectorAll('#live-paper-pdf .lp-rich-overlay')].map((mark) => {
    const box = mark.getBoundingClientRect();
    const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
    return [mark.dataset.overlayId, hit?.closest('.lp-rich-overlay')?.dataset.overlayId ?? null];
  })"""

#: The mark reached a little above and below the mark that stands alone.
AROUND = """(reach) => {
  const box = document.querySelector('.lp-rich-overlay[data-overlay-id=alone]').getBoundingClientRect();
  return [box.top - reach, box.bottom + reach].map((y) =>
    document.elementFromPoint(box.x + box.width / 2, y)?.closest('.lp-rich-overlay')?.dataset.overlayId ?? null);
}"""


@pytest.fixture(name="phone", params=SCREENS, ids=["390-touch", "390-mouse", "430-touch", "430-mouse"])
def _phone(request, evidence_host, mounted_browser):  # noqa: F811
    width, context = request.param
    root = evidence_host.roots["alice"]
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"] = [
        dict(claims["claims"][0], claim_id=name, claim_type="value")
        for name in (*PLACES, *INSIDE)
    ]
    registry.write_text(json.dumps(claims))
    pdf = hashlib.sha256((root / "manuscript.pdf").read_bytes()).hexdigest()
    anchors = {name: {"page": 1, "bbox": bbox} for name, bbox in PLACES.items()}
    anchors |= {name: {"page": 1, **anchor} for name, anchor in INSIDE.items()}
    (root / "pdf-anchors.json").write_text(json.dumps({"pdf_sha256": pdf, "anchors": anchors}))
    with _reader(mounted_browser, width=width, height=844, **context) as page:
        page.lp_reach = 6 if context else 3
        page.locator(".lp-rich-overlay[data-overlay-id=alone]").wait_for(state="attached")
        page.locator(".lp-rich-overlay[data-overlay-id=alone]").scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        yield page


def test_the_middle_of_every_mark_belongs_to_that_mark(phone):
    # Arrange
    marks = sorted([*PLACES, "number", "number", "sentence", "sentence", "sentence"])
    # Act
    reached = phone.evaluate(REACHED)
    # Assert
    assert sorted(reached) == [[name, name] for name in marks]


def test_a_number_that_stands_alone_keeps_its_wide_area(phone):
    # Arrange
    expected = ["alone", "alone"]
    # Act
    reached = phone.evaluate(AROUND, phone.lp_reach)
    # Assert
    assert reached == expected


def test_a_press_opens_the_number_under_it(phone):
    # Arrange
    box = phone.locator(".lp-rich-overlay[data-overlay-id=upper]").bounding_box()
    # Act
    phone.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    phone.locator(".lp-claim-detail").first.wait_for(state="attached")
    # Assert
    assert phone.locator(".lp-claim-detail").first.get_attribute("data-claim-id") == "upper"


# EOF
