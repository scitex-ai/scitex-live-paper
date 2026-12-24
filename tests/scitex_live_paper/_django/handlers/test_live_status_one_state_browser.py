"""Every place in the reader shows the same present state, in Chromium (no mocks).

The paper of ``test__present.py``: two numbers from ``data/sample.csv`` and two
claims at the end of a longer path. A file is changed on disk; the banner, the
counts, the rows, the marks on the PDF, the selected claim's pane, the ticks of
its chain and the large graph page must all follow, and the numbers that do not
rest on that file must not.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from django.test import override_settings
from django.urls import include, path
from scitex_live_paper import BundleContext, BundleSource, mount

from .test_evidence_pages_browser import mounted_browser  # noqa: F401
from .test_live_status_browser import RECHECK
from .test_pdf_reader_pages_browser import _reader, _shot

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evidence"))
from test__present import FILES, RESULT, SCRIPT, TABLE, make_article, make_paper  # noqa: E402

LANGUAGES = {"en-US": "en", "ja-JP": "ja"}

SEEN = """() => {
  const shown = (e) => !!e && e.getClientRects().length > 0;
  const groups = Object.fromEntries([...document.querySelectorAll('.lp-claim[data-claim-id]')]
    .map((row) => [row.dataset.claimId, row.dataset.presentGroup]));
  const chain = Object.fromEntries([...document.querySelectorAll('.lp-chain-row[data-node-id]')]
    .map((row) => [row.querySelector('.lp-chain-name').textContent, row.dataset.state]));
  const banner = document.querySelector('#live-paper-live-status');
  return {
    rows: groups,
    marks: Object.fromEntries([...document.querySelectorAll('.lp-rich-overlay')]
      .map((mark) => [mark.dataset.overlayId, mark.dataset.status])),
    counts: Object.fromEntries([...document.querySelectorAll('.lp-claim-summary-state')]
      .filter((chip) => chip.dataset.count !== '0').map((chip) => [chip.dataset.group, Number(chip.dataset.count)])),
    banner: shown(banner) ? banner.innerText : '',
    named: [...document.querySelectorAll('#live-paper-live-status [data-claim-id]')].map((b) => b.dataset.claimId),
    pane: document.querySelector('.lp-claim-detail .lp-present')?.dataset.group ?? null,
    said: document.querySelector('.lp-claim-detail .lp-present')?.innerText ?? '',
    green: [...document.querySelectorAll('.lp-claim-detail [data-status="supported"], .lp-claim-detail [data-status="verification-verified"]')].length,
    chain,
  };
}"""


@pytest.fixture
def served(tmp_path):
    """Serve the paper from its own project; yields ``(project, serve)``."""
    project = make_paper(tmp_path)

    def serve(root=project, **settings):
        context = BundleContext(
            source=BundleSource.from_directory(root),
            resource_root=root,
            api_base="/mounted/paper/api/",
        )
        urlconf = type(
            "OneStateURLConf",
            (),
            {
                "urlpatterns": [
                    path(
                        "mounted/paper/",
                        include(mount(resolver=lambda request, **_: context)),
                    )
                ]
            },
        )
        return override_settings(
            ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"], **settings
        )

    return project, serve


def _open(page, claim_id="DIFF"):
    page.wait_for_selector(
        f'.lp-rich-overlay[data-overlay-id="{claim_id}"]', state="attached"
    )
    page.evaluate("id => { location.hash = 'claim-' + id; }", claim_id)
    page.wait_for_selector(
        f".lp-claim-detail[data-claim-id='{claim_id}'] .lp-chain-row", state="attached"
    )


def _settled(page, group, claim_id="DIFF"):
    page.wait_for_selector(
        f'.lp-claim[data-claim-id="{claim_id}"][data-present-group="{group}"]',
        state="attached",
    )
    page.wait_for_selector(
        f'.lp-claim-detail .lp-present[data-group="{group}"]', state="attached"
    )
    page.wait_for_selector(".lp-claim-detail .lp-chain-row", state="attached")


@pytest.mark.parametrize("locale", list(LANGUAGES))
def test_an_untouched_paper_is_green_everywhere(served, mounted_browser, locale):  # noqa: F811
    # Arrange
    _, serve = served
    # Act
    with serve(), _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page)
        _settled(page, "verified")
        seen = page.evaluate(SEEN)
        _shot(page, f"one-state-unchanged-{locale}")
    # Assert
    assert (
        set(seen["rows"].values()),
        seen["counts"],
        seen["banner"],
        seen["pane"],
        set(seen["chain"].values()),
    ) == ({"verified"}, {"verified": 4}, "", "verified", {"verified"}), seen


@pytest.mark.parametrize("locale", list(LANGUAGES))
@pytest.mark.parametrize(
    ("changed", "old", "new", "name"),
    [
        (RESULT, "6.9", "5.4", "comparison.json"),
        (TABLE, "53.2", "93.2", "seedlings.csv"),
        (SCRIPT, "compare", "other", "compare.py"),
    ],
)
def test_a_changed_file_shows_in_every_place_and_only_for_what_rests_on_it(
    served, mounted_browser, locale, changed, old, new, name
):  # noqa: F811
    # Arrange: the reader is open on the number, all is green.
    project, serve = served
    with serve(), _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page)
        _settled(page, "verified")
        # Act
        (project / changed).write_text(FILES[changed].replace(old, new))
        page.evaluate(RECHECK)
        _settled(page, "changed")
        seen = page.evaluate(SEEN)
        _shot(page, f"one-state-changed-{Path(name).stem}-{locale}")
        graph = page.context.new_page()
        graph.goto(page.evaluate("document.querySelector('.lp-claim-graph-link').href"))
        page_state = graph.locator(".lp-claim-evidence").get_attribute("data-support")
        page_words = graph.locator(".lp-claim-verdict").inner_text()
        _shot(graph, f"one-state-graph-{Path(name).stem}-{locale}")
    expected = {
        "A_MEAN": "verified",
        "B_MEAN": "verified",
        "DIFF": "changed",
        "TALLER": "changed",
    }
    # Assert
    assert (
        seen["rows"],
        seen["marks"],
        seen["counts"],
        seen["named"],
        name in seen["banner"],
        seen["pane"],
        name in seen["said"],
        seen["green"],
        {file for file, state in seen["chain"].items() if state == "changed"} - {name},
        page_state,
        name in page_words,
    ) == (
        expected,
        expected,
        {"verified": 2, "changed": 2},
        ["DIFF", "TALLER"],
        True,
        "changed",
        True,
        0,
        {"DIFF"} & seen["chain"].keys() or {"the claim"},
        "not_supported",
        True,
    ), seen


def test_the_chip_of_changed_numbers_has_the_red_of_the_failed_ones(served, mounted_browser):  # noqa: F811
    # Arrange
    project, serve = served
    (project / TABLE).write_text("other\n")
    with serve(), _reader(mounted_browser, 1_440, 900) as page:
        _open(page)
        _settled(page, "changed")
        # Act
        red, chip = page.evaluate("""() => {
          const chip = document.querySelector('.lp-claim-summary-state[data-group="changed"]');
          const probe = document.createElement('i');
          probe.style.color = 'var(--lp-group-failed)';
          chip.append(probe);
          return [getComputedStyle(probe).color, getComputedStyle(chip).borderTopColor];
        }""")
    # Assert
    assert chip == red


def test_changed_back_is_green_again(served, mounted_browser):  # noqa: F811
    # Arrange
    project, serve = served
    (project / TABLE).write_text("other\n")
    with serve(), _reader(mounted_browser, 1_440, 900) as page:
        _open(page)
        _settled(page, "changed")
        # Act
        (project / TABLE).write_text(FILES[TABLE])
        page.evaluate(RECHECK)
        page.wait_for_selector(
            '.lp-claim[data-claim-id="DIFF"][data-present-group="verified"]',
            state="attached",
        )
        seen = page.evaluate(SEEN)
    # Assert
    assert (seen["counts"], seen["banner"]) == ({"verified": 4}, ""), seen


@pytest.mark.parametrize("locale", list(LANGUAGES))
def test_a_file_that_is_not_there_is_neutral_everywhere(
    served, mounted_browser, locale
):  # noqa: F811
    # Arrange
    project, serve = served
    (project / TABLE).unlink()
    # Act
    with serve(), _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page)
        _settled(page, "unchecked")
        seen = page.evaluate(SEEN)
        _shot(page, f"one-state-missing-{locale}")
    # Assert: no banner, no red, no green.
    assert (
        seen["counts"],
        seen["marks"]["DIFF"],
        seen["banner"],
        seen["green"],
        seen["chain"]["seedlings.csv"],
        "seedlings.csv" in seen["said"],
    ) == ({"verified": 2, "unchecked": 2}, "neutral", "", 0, "unchecked", True), seen


@pytest.mark.parametrize("locale", list(LANGUAGES))
def test_a_copy_without_its_files_shows_the_day_of_its_record(
    served, mounted_browser, tmp_path, locale
):  # noqa: F811
    # Arrange: only the paper, its claims and its report are published.
    project, serve = served
    public = tmp_path / "public"
    public.mkdir()
    for name in ("manuscript.pdf", "claims.json", "evidence-report.json"):
        (public / name).write_bytes((project / name).read_bytes())
    # Act
    with serve(public), _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page)
        _settled(page, "recorded")
        seen = page.evaluate(SEEN)
        _shot(page, f"one-state-as-recorded-{locale}")
    # Assert
    assert (
        seen["counts"],
        set(seen["marks"].values()),
        seen["banner"],
        "2026-12-20" in seen["said"],
        seen["green"],
        "verified" in seen["chain"].values(),
    ) == ({"recorded": 4}, {"neutral"}, "", True, 0, False), seen


def test_nothing_is_green_while_the_files_are_being_read(served, mounted_browser):  # noqa: F811
    # Arrange: the server's answers are held back.
    _, serve = served
    held = []
    with serve(), _reader(mounted_browser, 1_440, 900) as page:
        page.route("**/api/live-status*", held.append)
        page.reload()
        _open(page)
        _settled(page, "checking")
        before = page.evaluate(SEEN)
        _shot(page, "one-state-checking")
        # Act
        held[-1].continue_()  # the reloaded page's own question
        _settled(page, "verified")
        after = page.evaluate(SEEN)
    # Assert
    assert (before["counts"], set(before["marks"].values()), before["pane"], before["green"],
            set(before["chain"].values()), after["counts"]) == (
        {"checking": 4}, {"neutral"}, "checking", 0, {"checking"}, {"verified": 4}), before


def test_the_button_reads_every_file_again(served, mounted_browser):  # noqa: F811
    # Arrange
    _, serve = served
    with serve(), _reader(mounted_browser, 1_440, 900) as page:
        page.locator("#lp-all-claims-tab").click()
        page.wait_for_selector("#live-paper-live-checked")
        # Act
        with page.expect_request(lambda request: "live-status" in request.url) as asked:
            page.locator(".lp-live-recheck-button").click()
        url = asked.value.url
    # Assert
    assert "full=1" in url


@pytest.mark.parametrize("locale", list(LANGUAGES))
def test_a_step_without_a_file_carries_no_mark_and_the_articles_copy_is_shown(served, mounted_browser, tmp_path, locale):  # noqa: F811
    # Arrange: an article whose number is calculated in two steps.
    project, article = make_article(tmp_path)
    context = BundleContext(source=BundleSource.from_directory(article), resource_root=project,
                            api_base="/mounted/paper/api/")
    urlconf = type("ArticleURLConf", (), {"urlpatterns": [
        path("mounted/paper/", include(mount(resolver=lambda request, **_: context)))]})
    # Act
    with override_settings(ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]), \
            _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page, "jobs")
        _settled(page, "verified", "jobs")
        page.wait_for_selector(".lp-claim-detail >> text=/^month/")
        seen = page.evaluate(SEEN)
        icons = page.evaluate("""() => [...document.querySelectorAll('.lp-chain-row[data-state="step"]')]
          .map((row) => row.querySelector('.lp-chain-icon').textContent)""")
        _shot(page, f"one-state-steps-{locale}")
    # Assert
    assert (seen["counts"], sorted(seen["chain"].values()), set(icons),
            "SERI calculates 4.5% = (a - b) / b" in seen["chain"]) == (
        {"verified": 3}, ["step", "step", "verified", "verified"], {""}, True), seen


def _declare(project, claim_id="DIFF"):
    """The record says that a step behind the number was declared by hand."""
    file = project / "evidence-report.json"
    report = json.loads(file.read_text())
    entry = next(c for c in report["claims"] if c["claim_id"] == claim_id)
    entry["declared_exception"] = {"reason": "copied from the notebook", "steps": ["compare.py"]}
    file.write_text(json.dumps(report))


@pytest.mark.parametrize("locale", list(LANGUAGES))
def test_a_declared_number_is_an_exception_and_never_green(served, mounted_browser, locale):  # noqa: F811
    # Arrange: claims.json alone says "verified".
    project, serve = served
    _declare(project)
    # Act
    with serve(), _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page)
        _settled(page, "exception")
        seen = page.evaluate(SEEN)
        _shot(page, f"one-state-declared-{locale}")
    # Assert
    assert (seen["rows"]["DIFF"], seen["marks"]["DIFF"], seen["pane"], seen["green"]) == (
        "exception", "exception", "exception", 0), seen


@pytest.mark.parametrize("locale", list(LANGUAGES))
def test_a_declared_number_whose_file_changed_reads_changed(served, mounted_browser, locale):  # noqa: F811
    # Arrange
    project, serve = served
    _declare(project)
    (project / TABLE).write_text(FILES[TABLE].replace("53.2", "93.2"))
    # Act
    with serve(), _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page)
        _settled(page, "changed")
        seen = page.evaluate(SEEN)
        _shot(page, f"one-state-declared-changed-{locale}")
    # Assert
    assert (seen["rows"]["DIFF"], seen["marks"]["DIFF"], seen["pane"], "DIFF" in seen["named"], seen["green"]) == (
        "changed", "changed", "changed", True, 0), seen


@pytest.mark.parametrize(("locale", "said", "counted"), [
    ("en-US", "The author's reason: It names other users.", "of all these, 2 rest on files that are not published"),
    ("ja-JP", "著者の理由：It names other users.", "このうち2件は、公開していないファイルに基づいています"),
])
def test_a_file_that_is_not_published_is_said_and_counted(served, mounted_browser, locale, said, counted):  # noqa: F811
    # Arrange
    project, serve = served
    (project / TABLE).unlink()
    settings = project / ".scitex" / "live-paper" / "config.yaml"
    settings.parent.mkdir(parents=True)
    settings.write_text(f"not_published:\n  - path: {TABLE}\n    reason: It names other users.\n")
    # Act
    with serve(), _reader(mounted_browser, 1_440, 900, locale=locale) as page:
        _open(page)
        _settled(page, "recorded")
        seen = page.evaluate(SEEN)
        line = page.locator("#live-paper-live-checked").text_content()
        _shot(page, f"one-state-not-published-{locale}")
        page.locator("#lp-all-claims-tab").click()
        _shot(page, f"one-state-not-published-all-{locale}")
    # Assert
    assert (seen["counts"], seen["green"], seen["chain"]["seedlings.csv"], said in seen["said"], counted in line) == (
        {"verified": 2, "recorded": 2}, 0, "unchecked", True, True), (seen, line)
