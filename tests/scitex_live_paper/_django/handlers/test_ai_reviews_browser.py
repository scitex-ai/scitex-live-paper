"""The page of AI reviews in Chromium: opened from the reader, on a desk and on a phone (no mocks)."""

from __future__ import annotations

import pytest

from .test_ai_reviews import RECORD, name_records
from .test_evidence_pages import evidence_host  # noqa: F401 - shared real host fixture
from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_pdf_reader_pages_browser import _reader, _shot

TEXT = """# Verdict

The method is sound. See [the report](https://example.org/report).

| Point | Answer |
|---|---|
| Related work rests on abstracts | **Open.** It is named in the limits section of the paper |
| A_very_long_name_without_any_space_in_it_that_would_push_a_narrow_page_to_the_side | done |

> The comparison lacks a baseline.

```
one line of code that is much longer than the width of a phone and has to scroll by itself, not the page
```
"""


@pytest.mark.parametrize(("name", "width", "height", "locale", "link", "line"), [
    ("desk", 1_440, 900, "en-US", "AI reviews", "Written by an AI on behalf of the authors."),
    ("phone", 390, 844, "ja-JP", "AIによるレビュー", "著者の依頼でAIが書いたものです。"),
])
def test_a_reader_opens_the_reviews_from_the_paper(  # noqa: F811
    evidence_host, mounted_browser, name, width, height, locale, link, line  # noqa: F811
):
    # Arrange
    root = evidence_host.roots["alice"]
    name_records(root, RECORD, {**RECORD, "file": "round-2.md", "title": "Round 2"})
    (root / ".scitex/live-paper/reviews/round-1.md").write_text(TEXT)
    with _reader(mounted_browser, width, height, locale=locale) as page:
        said = page.locator(".lp-ai-reviews-link").inner_text().strip()
        _shot(page, f"ai-reviews-link-{name}")
        # Act
        page.locator(".lp-ai-reviews-link").click()
        page.wait_for_selector(".lp-ai-record")
        page.wait_for_selector("[data-stx-app-header-mounted]", state="attached")
        _shot(page, f"ai-reviews-{name}")
        seen = page.evaluate("""() => ({
          lines: [...document.querySelectorAll('.lp-ai-written')].map((e) => e.getClientRects().length > 0 && e.innerText),
          wide: document.documentElement.scrollWidth > document.documentElement.clientWidth,
          titles: document.querySelector('.lp-static-header-fallback').getClientRects().length,
          cut: [...document.querySelectorAll('.lp-ai-text table')].some((t) => t.scrollWidth > t.clientWidth),
          rel: document.querySelector('.lp-ai-text a').rel,
        })""")
        errors = page.lp_errors
    # Assert
    assert (said, len(seen["lines"]), all(line in text for text in seen["lines"]), seen["wide"], seen["titles"], seen["cut"],
            seen["rel"], errors) == (
        link, 3, True, False, 0, False, "noopener noreferrer nofollow", []), seen
