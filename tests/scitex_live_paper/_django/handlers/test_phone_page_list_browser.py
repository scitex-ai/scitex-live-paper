"""On a phone the closed page list takes no room from the paper, in Chromium (no mocks).

The list opens and closes by a button in the bar above the paper. On a wide
screen it stays the rail at the side, with its own small button.
"""

from __future__ import annotations

from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot, _twelve_page_paper

LIST = "#live-paper-navigation"
BUTTON = ".lp-reader-pages-toggle"
ROOM = """() => {
  const all = document.querySelector('.lp-reader-workspace').getBoundingClientRect();
  const paper = document.querySelector('.lp-reader-document').getBoundingClientRect();
  return Math.round(all.width - paper.width);
}"""


def _ready(page):
    page.locator(f"{LIST}:not([hidden])").wait_for(state="attached")
    page.wait_for_timeout(400)


def test_on_a_phone_the_closed_list_takes_no_width(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        # Act
        _ready(page)
        _shot(page, "phone-page-list-closed-390x844")
        taken = page.evaluate(ROOM)
    # Assert
    assert taken <= 2


def test_on_a_phone_the_button_opens_the_list(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        _ready(page)
        # Act
        page.locator(BUTTON).click(timeout=5_000)
        page.wait_for_timeout(300)
        _shot(page, "phone-page-list-open-390x844")
        pages = page.locator(f"{LIST} .rpdf-nav-pages button").first.is_visible()
    # Assert
    assert pages


def test_on_a_phone_the_button_says_whether_the_list_is_open(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        _ready(page)
        button = page.locator(BUTTON)
        said = [button.get_attribute("aria-expanded", timeout=5_000)]
        # Act: open by the button, close by the list's own
        button.click()
        page.wait_for_timeout(200)
        said.append(button.get_attribute("aria-expanded"))
        page.locator(f"{LIST} .rpdf-nav-toggle").click()
        page.wait_for_timeout(200)
        said.append(button.get_attribute("aria-expanded"))
    # Assert
    assert said == ["false", "true", "false"]


def test_on_a_phone_closing_the_list_gives_the_keys_back_to_the_button(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 390, 844) as page:
        _ready(page)
        page.locator(BUTTON).click(timeout=5_000)
        page.locator(f"{LIST} .rpdf-nav-toggle").focus()
        # Act
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        there = page.evaluate(f"document.activeElement.matches('{BUTTON}')")
    # Assert
    assert there


def test_a_wide_screen_has_the_rail_and_no_button(evidence_host, mounted_browser):  # noqa: F811
    # Arrange
    _twelve_page_paper(evidence_host)
    with _reader(mounted_browser, 1_280, 800) as page:
        # Act
        _ready(page)
        seen = (page.locator(LIST).is_visible(), page.locator(BUTTON).is_visible())
    # Assert
    assert seen == (True, False)
