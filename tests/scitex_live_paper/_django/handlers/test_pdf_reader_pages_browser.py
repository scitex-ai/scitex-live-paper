"""The reader stays fast on a long paper, in Chromium (no mocks).

A real mounted Django server and the real reader over a real 12-page PDF:
only the pages near the viewport are rendered (and released again when the
reader scrolls away); a refit keeps the reader's place instead of jumping
back to page 1; the page rail reaches a page that is not rendered yet; on a
phone the page list starts closed and the claim sheet sits below the paper
instead of covering it; the bundle graph is drawn with readable labels and
its 3 MB mermaid bundle is fetched only when a graph is first drawn.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import threading
from pathlib import Path
from wsgiref.simple_server import make_server

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.handlers.wsgi import WSGIHandler
from scitex_live_paper import BundleContext, BundleSource

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import PatientServer, QuietHandler, mounted_browser  # noqa: F401

TWELVE_PAGES = Path(__file__).resolve().parents[2] / "fixtures" / "twelve-pages.pdf"

PAGE_LIST = "#live-paper-navigation"
PAGE_LIST_BUTTON = ".lp-reader-pages-toggle"
PAGE_LIST_WIDTH = """() => {
  const all = document.querySelector('.lp-reader-workspace').getBoundingClientRect();
  const paper = document.querySelector('.lp-reader-document').getBoundingClientRect();
  return Math.round(all.width - paper.width);
}"""


#: The page box (rendered or not) nearest the top of the reader's scroller.
PAGE_AT_TOP = """() => {
  const scroller = document.querySelector('.lp-reader-document');
  const top = scroller.getBoundingClientRect().top + 40;
  const pages = [...document.querySelectorAll('#live-paper-pdf > *')];
  return pages.findIndex((p) => p.getBoundingClientRect().bottom > top) + 1;
}"""


def _twelve_page_paper(host):
    root = host.roots["alice"]
    shutil.copyfile(TWELVE_PAGES, root / "manuscript.pdf")
    registry = root / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"] = [dict(claims["claims"][0], claim_id="value", claim_type="value")]
    registry.write_text(json.dumps(claims))
    (root / "pdf-anchors.json").write_text(
        json.dumps(
            {
                "pdf_sha256": hashlib.sha256(TWELVE_PAGES.read_bytes()).hexdigest(),
                "anchors": {"value": {"page": 1, "bbox": [72, 690, 200, 730]}},
            }
        )
    )
    return root


@contextlib.contextmanager
def _reader(browser, width, height, fragment="", **context):
    server = make_server(
        "127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), server_class=PatientServer, handler_class=QuietHandler
    )
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        extra_http_headers={"Authorization": "Bearer alice"},
        **context,
    )
    try:
        page = ctx.new_page()
        page.lp_errors = []
        page.on("pageerror", lambda error: page.lp_errors.append(str(error)))
        page.goto(
            f"http://127.0.0.1:{server.server_port}/mounted/paper/?project=alice{fragment}"
        )
        page.wait_for_selector("#live-paper-pdf .stx-pdf-page canvas")
        yield page
    finally:
        ctx.close()
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def _shot(page, name):
    """Save a screenshot when LP_SCREENSHOT_DIR is set (CI artifacts, review)."""
    directory = os.environ.get("LP_SCREENSHOT_DIR")
    if directory:
        Path(directory).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(directory) / f"{name}.png"))


def _page_boxes(page):
    """Per page slot: a sharp page (the SDK raster) and/or its soft preview."""
    return page.evaluate("""() => [...document.querySelectorAll('#live-paper-pdf > *')].map(
        (p, i) => ({page: i + 1, rendered: !!p.querySelector('.stx-pdf-page canvas'),
                    preview: !!p.querySelector('canvas.lp-pdf-page-preview')}))""")


#: Scroll the reader top to bottom at a steady speed, one step per frame, and
#: record per frame: its duration and how many visible page slots showed
#: nothing (neither a sharp page nor a preview).
STEADY_SCROLL = """async (pxPerSecond) => {
  const scroller = document.querySelector('.lp-reader-document');
  const slots = [...document.querySelectorAll('#live-paper-pdf > *')];
  const longTasks = [];
  const observer = new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) longTasks.push(entry.duration);
  });
  observer.observe({ type: 'longtask' });
  scroller.scrollTop = 0;
  await new Promise((resolve) => setTimeout(resolve, 300));
  const end = scroller.scrollHeight - scroller.clientHeight;
  const frames = [];
  const empty = [];
  let last = null;
  const t0 = performance.now();
  await new Promise((resolve) => {
    const step = (now) => {
      if (last !== null) frames.push(now - last);
      last = now;
      const view = scroller.getBoundingClientRect();
      empty.push(slots.filter((slot) => {
        const r = slot.getBoundingClientRect();
        return r.bottom > view.top && r.top < view.bottom && !slot.querySelector('canvas');
      }).length);
      const y = Math.min(end, (now - t0) / 1000 * pxPerSecond);
      scroller.scrollTop = y;
      if (y >= end) resolve(); else requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
  observer.disconnect();
  let run = 0, longestEmptyRun = 0;
  for (const count of empty) { run = count ? run + 1 : 0; longestEmptyRun = Math.max(longestEmptyRun, run); }
  return { frames: frames.length, longestEmptyRun, longestTask: Math.max(0, ...longTasks) };
}"""


def test_every_page_has_a_preview_so_a_fast_scroll_never_shows_an_empty_page(
    evidence_host, mounted_browser
):
    # Arrange: open the paper and let the previews be drawn (the reader looks
    # at page 1 meanwhile).
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_function(
            "[...document.querySelectorAll('#live-paper-pdf > *')].every("
            "(slot) => slot.querySelector('canvas.lp-pdf-page-preview'))",
            timeout=30_000,
        )
        boxes = _page_boxes(page)
        # Act: scroll the whole paper in about 2 s.
        result = page.evaluate(STEADY_SCROLL, 6_000)
        errors = page.lp_errors
    # Assert: a preview for every page and only a few sharp pages; no visible
    # slot was ever empty; no main-thread task long enough to stall the scroll
    # (the bound is loose for slow CI runners; locally the longest is ~20 ms).
    assert (
        all(box["preview"] for box in boxes),
        sum(box["rendered"] for box in boxes) <= 3,
        result["frames"] > 10,
        result["longestEmptyRun"],
        result["longestTask"] < 250,
        errors,
    ) == (True, True, True, 0, True, [])


def test_only_pages_near_the_viewport_are_rendered(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(1500)
        at_load = _page_boxes(page)
        # Act: jump to the end of the paper.
        page.evaluate("""() => { const s = document.querySelector('.lp-reader-document');
            s.scrollTop = s.scrollHeight; }""")
        page.wait_for_function(
            "document.querySelector('#live-paper-pdf > :last-child .stx-pdf-page canvas') !== null"
        )
        page.wait_for_timeout(500)
        at_end = _page_boxes(page)
        errors = page.lp_errors
    # Assert: 12 page boxes; a few rendered at a time; page 1 released at the end.
    assert (
        len(at_load),
        sum(box["rendered"] for box in at_load) <= 3,
        at_load[0]["rendered"],
        at_end[-1]["rendered"],
        at_end[0]["rendered"],
        sum(box["rendered"] for box in at_end) <= 3,
        errors,
    ) == (12, True, True, True, False, True, [])


def test_a_refit_keeps_the_reading_position(evidence_host, mounted_browser):
    # Arrange: reading page 8.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        page.evaluate("""() => { const s = document.querySelector('.lp-reader-document');
            const eighth = document.querySelectorAll('#live-paper-pdf > *')[7];
            s.scrollTop += eighth.getBoundingClientRect().top - s.getBoundingClientRect().top; }""")
        page.wait_for_timeout(500)
        before = page.evaluate(PAGE_AT_TOP)
        page.evaluate("""() => { const s = document.querySelector('.lp-reader-document');
            window.lpLowest = s.scrollTop;
            (function sample() { window.lpLowest = Math.min(window.lpLowest, s.scrollTop);
              requestAnimationFrame(sample); })(); }""")
        # Act: the reader pane narrows; the PDF refits to the new width.
        page.set_viewport_size({"width": 1100, "height": 800})
        page.wait_for_timeout(2000)
        after = page.evaluate(PAGE_AT_TOP)
        lowest_page = page.evaluate("""() => {
          const s = document.querySelector('.lp-reader-document');
          const pages = [...document.querySelectorAll('#live-paper-pdf > *')];
          const first = pages[0].offsetTop;
          return pages.findIndex((p) => p.offsetTop + p.offsetHeight - first > window.lpLowest) + 1;
        }""")
        errors = page.lp_errors
    # Assert: never thrown back toward page 1, and still on page 8.
    assert (before, after, lowest_page >= 7, errors) == (8, 8, True, [])


def test_a_rail_click_during_a_refit_is_kept(evidence_host, mounted_browser):
    # Arrange: the moment a refit resizes the first page slot (the synchronous
    # resize inside the refit, before its rendering is awaited), click page 9
    # in the rail: deterministic, no timing guesses.
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        page.wait_for_timeout(800)
        page.evaluate("""() => {
          const slot = document.querySelector('#live-paper-pdf > :first-child');
          const width = slot.style.width;
          const button = [...document.querySelectorAll('#live-paper-navigation .rpdf-nav-pages button')]
            .find((b) => b.textContent.trim() === 'Page 9');
          (function poll() {
            if (slot.style.width !== width) { window.lpClicked = true; button.click(); return; }
            requestAnimationFrame(poll);
          })();
        }""")
        # Act: narrow the reader, so the PDF refits to the new width.
        page.set_viewport_size({"width": 1100, "height": 800})
        page.wait_for_function("window.lpClicked === true")
        page.wait_for_timeout(2500)
        landed = page.evaluate(PAGE_AT_TOP)
        errors = page.lp_errors
    # Assert: the reader's click wins over the refit's position restore.
    assert (landed, errors) == (9, [])


def test_the_page_rail_reaches_a_page_not_rendered_yet(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1280, 800) as page:
        rail = page.get_by_role("navigation", name="PDF navigation")
        target = rail.get_by_role("button", name="Page 9", exact=True)
        target.scroll_into_view_if_needed()
        # Act
        target.click()
        page.wait_for_function(
            "document.querySelectorAll('#live-paper-pdf > *')[8].querySelector('.stx-pdf-page canvas') !== null"
        )
        landed = page.evaluate(PAGE_AT_TOP)
        errors = page.lp_errors
    # Assert
    assert (landed, errors) == (9, [])


def test_phone_rail_starts_minimized_and_the_claim_sheet_leaves_the_paper_visible(
    evidence_host, mounted_browser
):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(
        mounted_browser, 390, 844, "#claim-value", is_mobile=True, has_touch=True
    ) as page:
        # Act: the deep link opens the claim's sheet.
        page.wait_for_selector("#live-paper-claims .lp-claim-detail")
        page.wait_for_timeout(300)
        rail_collapsed = page.locator("#live-paper-navigation").get_attribute(
            "data-collapsed"
        )
        paper = page.locator(".lp-reader-document").bounding_box()
        sheet = page.locator("#live-paper-claims").bounding_box()
        first_page = page.locator("#live-paper-pdf > :first-child").bounding_box()
        _shot(page, "reader-phone-claim-sheet")
        errors = page.lp_errors
    # Assert: rail minimized; the paper fills the width above the sheet.
    assert (
        rail_collapsed,
        sheet["y"] >= paper["y"] + paper["height"] - 1,
        paper["height"] >= sheet["height"],
        first_page["width"] <= paper["width"],
        first_page["width"] >= 0.8 * paper["width"],
        errors,
    ) == ("", True, True, True, True, [])


def test_bundle_graph_has_readable_labels_and_loads_mermaid_on_demand(
    evidence_host, mounted_browser
):
    # Arrange: a bundle without an evidence report shows the bundle graph.
    root = _twelve_page_paper(evidence_host)
    evidence_host.contexts["alice"] = BundleContext(
        source=BundleSource.from_directory(root),
        resource_root=root,
        api_base="/mounted/paper/api/",
    )
    with _reader(mounted_browser, 1280, 800) as page:
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        page.wait_for_timeout(800)
        mermaid_at_boot = any("mermaid.min.js" in url for url in requests)
        # Act: open the claim from the claim list.
        page.locator("#live-paper-claims").get_by_role(
            "button", name="value", exact=True
        ).click()
        page.wait_for_selector("#live-paper-claims .lp-claim-dag-svg svg .node")
        graph = page.evaluate("""() => {
          const svg = document.querySelector('#live-paper-claims .lp-claim-dag-svg svg');
          const text = [...svg.querySelectorAll('.node text')];
          const label = text.find((t) => t.textContent.includes('03_analyze.py'));
          const box = label && label.closest('.node').querySelector('rect, polygon, path');
          return {
            foreignObjects: svg.querySelectorAll('foreignObject').length,
            labelled: !!label && label.getBBox().width > 0,
            contrast: !!label && getComputedStyle(label).fill !== getComputedStyle(box).fill,
          };
        }""")
        mermaid_on_open = any("mermaid.min.js" in url for url in requests)
        errors = page.lp_errors
    # Assert
    assert (mermaid_at_boot, mermaid_on_open, graph, errors) == (
        False,
        True,
        {"foreignObjects": 0, "labelled": True, "contrast": True},
        [],
    )


def _wait_for_page_list(page):
    page.locator(f"{PAGE_LIST}:not([hidden])").wait_for(state="attached")
    page.wait_for_timeout(400)


def test_on_a_phone_the_closed_list_takes_no_width(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        # Act
        _wait_for_page_list(page)
        _shot(page, "phone-page-list-closed-390x844")
        taken = page.evaluate(PAGE_LIST_WIDTH)
    # Assert
    assert taken <= 2


def test_on_a_phone_the_button_opens_the_list(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        _wait_for_page_list(page)
        # Act
        page.locator(PAGE_LIST_BUTTON).click(timeout=5_000)
        page.wait_for_timeout(300)
        _shot(page, "phone-page-list-open-390x844")
        pages = page.locator(f"{PAGE_LIST} .rpdf-nav-pages button").first.is_visible()
    # Assert
    assert pages


def test_on_a_phone_the_button_says_whether_the_list_is_open(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        _wait_for_page_list(page)
        button = page.locator(PAGE_LIST_BUTTON)
        said = [button.get_attribute("aria-expanded", timeout=5_000)]
        # Act: open by the button, close by the list's own
        button.click()
        page.wait_for_timeout(200)
        said.append(button.get_attribute("aria-expanded"))
        page.locator(f"{PAGE_LIST} .rpdf-nav-toggle").click()
        page.wait_for_timeout(200)
        said.append(button.get_attribute("aria-expanded"))
    # Assert
    assert said == ["false", "true", "false"]


def test_on_a_phone_closing_the_list_gives_the_keys_back_to_the_button(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        _wait_for_page_list(page)
        page.locator(PAGE_LIST_BUTTON).click(timeout=5_000)
        page.locator(f"{PAGE_LIST} .rpdf-nav-toggle").focus()
        # Act
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        there = page.evaluate(f"document.activeElement.matches('{PAGE_LIST_BUTTON}')")
    # Assert
    assert there


def test_a_wide_screen_has_the_rail_and_no_button(evidence_host, mounted_browser):
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_280, 800) as page:
        # Act
        _wait_for_page_list(page)
        seen = (page.locator(PAGE_LIST).is_visible(), page.locator(PAGE_LIST_BUTTON).is_visible())
    # Assert
    assert seen == (True, False)
