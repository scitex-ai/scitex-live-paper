"""The reader's drop-down menus close on an outside press or Escape, in Chromium (no mocks).

A real mounted Django server and the real reader over a real 12-page PDF whose
host describes its version (so the version list shows), on a laptop (clicks)
and a phone (taps): a menu, once open, closes when the reader presses anywhere
else -- the app header, the paper itself (a PDF.js canvas), the claims pane,
or inside an embedded frame, whose presses never reach the page -- and when
Escape is pressed, which gives focus back to the menu's button; a press inside
the menu leaves it open. The Download ▾ menu is in the toolbar on a laptop
only (a phone has the downloads in the paper's long-press menu).
"""

from __future__ import annotations

import dataclasses

import pytest

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper

LAPTOP = (1_280, 800, {})
PHONE = (390, 844, {"is_mobile": True, "has_touch": True})
DOWNLOADS = ".lp-pdf-variants"
VERSIONS = "#live-paper-stage-notice"

CASES = [
    pytest.param(DOWNLOADS, *LAPTOP, id="downloads-laptop-1280x800"),
    pytest.param(VERSIONS, *LAPTOP, id="versions-laptop-1280x800"),
    pytest.param(VERSIONS, *PHONE, id="versions-phone-390x844"),
]

#: The host's paper-version/1 record: two tags, so the version line is a menu.
VERSION = {
    "schema": "paper-version/1",
    "tag": "v1.2.0",
    "changes": 2,
    "tags": [
        {"name": "v1.2.0", "date": "2026-12-01T10:00:00+00:00"},
        {"name": "v1.1.0", "date": "2026-11-02T09:00:00+00:00"},
    ],
}

#: A point on a region that is not itself a control (a press there means
#: "elsewhere", not "press this button"): scanned along the region's upper row.
QUIET_POINT = """(selector) => {
  const box = document.querySelector(selector).getBoundingClientRect();
  const y = box.top + Math.min(box.height / 2, 24);
  const controls = 'a, button, input, select, summary, label, textarea, [role=tab], details';
  for (let x = box.left + 4; x < box.right - 4; x += 6) {
    const hit = document.elementFromPoint(x, y);
    if (hit && !hit.closest(controls)) return { x, y };
  }
  return null;
}"""

#: A frame inside the reader (a host widget, the HTML manuscript view): its
#: presses are the frame's own and never bubble to the reader's document.
ADD_FRAME = """() => {
  const frame = document.createElement('iframe');
  frame.id = 'lp-test-frame';
  frame.srcdoc = '<body style="margin:0;height:100vh;background:#eee"><p>frame</p></body>';
  Object.assign(frame.style, { position: 'fixed', left: '0', bottom: '0', width: '160px',
    height: '120px', zIndex: 10060, border: '0' });
  document.body.append(frame);
}"""


def _press(page, touch, x, y):
    if touch:
        page.touchscreen.tap(x, y)
    else:
        page.mouse.click(x, y)


def _is_open(page, menu):
    page.wait_for_timeout(150)
    return page.evaluate("(menu) => document.querySelector(menu).open", menu)


def _open(page, menu):
    if not page.evaluate("(menu) => document.querySelector(menu).open", menu):
        page.locator(f"{menu} > summary").click()
    page.wait_for_function("(menu) => document.querySelector(menu).open", arg=menu)


def _open_then_press_on(page, menu, touch, selector):
    """Open the menu, press a quiet point of `selector`; is the menu still open?"""
    _open(page, menu)
    point = page.evaluate(QUIET_POINT, selector)
    if not point:
        return f"no quiet point on {selector}"
    _press(page, touch, point["x"], point["y"])
    return _is_open(page, menu)


def _set_drawer(page, opened):
    """On a phone the claims pane is a drawer behind the evidence toggle."""
    toggle = page.locator(".lp-reader-evidence-toggle")
    if (
        toggle.is_visible()
        and (toggle.get_attribute("aria-expanded") == "true") != opened
    ):
        toggle.click()
        page.wait_for_timeout(400)


@pytest.mark.parametrize(("menu", "width", "height", "device"), CASES)
def test_a_menu_closes_on_an_outside_press_and_on_escape(
    evidence_host, mounted_browser, menu, width, height, device
):
    # Arrange
    _twelve_page_paper(evidence_host)
    evidence_host.contexts["alice"] = dataclasses.replace(
        evidence_host.contexts["alice"], paper_version=VERSION
    )
    touch = bool(device.get("has_touch"))
    name = menu.strip("#.")
    with _reader(mounted_browser, width, height, **device) as page:
        page.locator(f"{menu} > summary").wait_for()
        page.evaluate(ADD_FRAME)
        results = {}
        # Act: open, then press elsewhere -- the header, the paper, the claims pane.
        results["header"] = _open_then_press_on(
            page, menu, touch, "[data-stx-app-header]"
        )
        results["paper"] = _open_then_press_on(
            page, menu, touch, "#live-paper-pdf .stx-pdf-page canvas"
        )
        _set_drawer(page, True)
        _open(page, menu)
        _shot(page, f"menu-{name}-open-{width}x{height}")
        results["claims pane"] = _open_then_press_on(
            page, menu, touch, ".live-paper-claims"
        )
        _shot(page, f"menu-{name}-closed-{width}x{height}")
        _set_drawer(page, False)
        # Inside an embedded frame (its presses never reach this document).
        _open(page, menu)
        frame = page.locator("#lp-test-frame").bounding_box()
        _press(page, touch, frame["x"] + 40, frame["y"] + 60)
        results["frame"] = _is_open(page, menu)
        # Escape closes it and gives focus back to its button.
        _open(page, menu)
        page.keyboard.press("Escape")
        results["escape"] = _is_open(page, menu)
        focus_back = page.evaluate(
            "(menu) => document.activeElement === document.querySelector(menu + ' > summary')",
            menu,
        )
        # A press inside the menu (on its open panel) keeps it open.
        _open(page, menu)
        inside = page.locator(f"{menu} > :not(summary)").first.bounding_box()
        _press(page, touch, inside["x"] + inside["width"] - 6, inside["y"] + 3)
        results["inside"] = _is_open(page, menu)
        errors = page.lp_errors
    # Assert: closed after every outside press and Escape; open after an inside one.
    assert (results, focus_back, errors) == (
        {
            "header": False,
            "paper": False,
            "claims pane": False,
            "frame": False,
            "escape": False,
            "inside": True,
        },
        True,
        [],
    )
