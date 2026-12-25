"""PyMuPDF does not support threads: whatever reads a PDF here takes its turn."""

import json
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
import pytest
from scitex_live_paper import coverage
from scitex_live_paper.coverage import scan_coverage
from scitex_live_paper.evidence.preview import PreviewError, preview_file
from scitex_sdk import turns

PATIENCE = 60
PACKAGE = Path(coverage.__file__).parent
PYMUPDF = str(Path(pymupdf.__file__).parent)


def _four_pages() -> bytes:
    """Each page with an open number, a ruled table and a link."""
    with pymupdf.open() as pdf:
        for number, word in enumerate(("alpha", "beta", "gamma", "delta")):
            page = pdf.new_page()
            page.insert_text(
                (72, 100 + 20 * number), f"The {word} group had {number}5 cases."
            )
            for row in range(4):
                for column in range(3):
                    x, y = 72 + 90 * column, 300 + 20 * row
                    page.draw_rect(pymupdf.Rect(x, y, x + 90, y + 20))
                    page.insert_text((x + 5, y + 14), f"{row}.{column}{number}")
            page.insert_link(
                {
                    "kind": pymupdf.LINK_URI,
                    "from": pymupdf.Rect(72, 500, 200, 520),
                    "uri": "https://example.org",
                }
            )
        return pdf.tobytes()


@pytest.fixture(scope="module")
def paper():
    return _four_pages()


@pytest.fixture
def patient():
    """A busy machine takes long for a page; nobody gives up in this test."""
    before, turns.MAX_WAIT_SECONDS = turns.MAX_WAIT_SECONDS, 10 * PATIENCE
    yield
    turns.MAX_WAIT_SECONDS = before


@pytest.fixture
def turn_taken():
    """Another thread has the turn, and nobody waits long for it."""
    taken, over = threading.Event(), threading.Event()

    def hold():
        with turns.pdf(wait=PATIENCE):
            taken.set()
            over.wait(PATIENCE)

    thread = threading.Thread(target=hold)
    thread.start()
    assert taken.wait(PATIENCE)
    before, turns.MAX_WAIT_SECONDS = turns.MAX_WAIT_SECONDS, 0.05
    yield
    turns.MAX_WAIT_SECONDS = before
    over.set()
    thread.join(PATIENCE)


def calls_without_the_turn(work):
    """The functions of PyMuPDF that ran in this thread while it had no turn."""
    found = {"inside": 0, "outside": set()}

    def note(frame, event, _argument):
        if event == "call" and frame.f_code.co_filename.startswith(PYMUPDF):
            if turns._pdf_queue.is_mine():
                found["inside"] += 1
            else:
                found["outside"].add(frame.f_code.co_name)

    sys.setprofile(note)
    try:
        work()
    finally:
        sys.setprofile(None)
    return found["inside"] > 0, found["outside"]


def refused(content, page):
    with pytest.raises(PreviewError):
        preview_file("paper.pdf", content, page=page)


@pytest.mark.parametrize(
    "work",
    [
        lambda pdf: scan_coverage(pdf, [], legend={"statuses": []}),
        lambda pdf: scan_coverage(b"%PDF-1.7 broken", []),
        lambda pdf: preview_file("paper.pdf", pdf, page=2),
        lambda pdf: refused(pdf, page=9),
        lambda pdf: refused(b"%PDF-1.7 broken", page=1),
    ],
    ids=["coverage", "coverage-broken", "preview", "preview-no-page", "preview-broken"],
)
def test_pymupdf_is_used_and_freed_inside_the_turn_only(paper, work):
    # Arrange
    run = lambda: work(paper)
    # Act
    used, outside = calls_without_the_turn(run)
    # Assert
    assert (used, outside) == (True, set())


def test_no_other_module_uses_pymupdf():
    # Arrange
    known = {"coverage.py", "_coverage/_layout.py", "evidence/preview.py"}
    # Act
    found = {
        path.relative_to(PACKAGE).as_posix()
        for path in PACKAGE.rglob("*.py")
        if "pymupdf" in (text := path.read_text(encoding="utf-8")) or "fitz" in text
    }
    # Assert: a new one must take the turn, and then belongs in this list.
    assert found == known


@pytest.fixture
def turn_seconds():
    before = coverage._TURN_SECONDS
    yield lambda seconds: setattr(coverage, "_TURN_SECONDS", seconds)
    coverage._TURN_SECONDS = before


def test_a_scan_in_many_turns_finds_what_a_scan_in_one_turn_finds(paper, turn_seconds):
    # Arrange
    turn_seconds(PATIENCE)
    in_one = scan_coverage(paper, [])
    turn_seconds(0)
    # Act
    page_by_page = scan_coverage(paper, [])
    # Assert
    assert (page_by_page, len(in_one["findings"]) >= 4) == (in_one, True)


def test_others_get_their_turn_while_a_long_paper_is_scanned(paper, turn_seconds):
    # Arrange: somebody who asks for the turn once the scan has begun.
    turn_seconds(0)
    order = []

    def other():
        with turns.pdf(wait=PATIENCE):
            order.append("other")

    somebody = threading.Thread(target=other)

    def work(pdf, index):
        order.append(index)
        if index == 0:
            somebody.start()
            while not turns._pdf_queue._waiting:
                time.sleep(0.001)
        time.sleep(0.1)  # a turn lasts at least as long as opening the file took

    # Act
    coverage._in_turns(paper, 4, work)
    somebody.join(PATIENCE)
    # Assert: before the last page. A machine slow to open the file may read two
    # pages in the first turn, so the exact place is not fixed.
    assert (order[0], order[-1], "other" in order) == (0, 3, True)


def test_many_readers_at_once_get_the_same_answers(paper, patient):
    # Arrange
    def read(number):
        if number % 2:
            return preview_file("paper.pdf", paper, page=2)
        return scan_coverage(paper, [])

    alone = [read(0), read(1)]
    # Act
    with ThreadPoolExecutor(6) as people:
        found = list(people.map(read, range(12)))
    # Assert
    assert found == alone * 6


@pytest.mark.parametrize(
    "work",
    [
        lambda pdf: scan_coverage(pdf, []),
        lambda pdf: preview_file("paper.pdf", pdf),
    ],
    ids=["coverage", "preview"],
)
def test_a_turn_that_is_not_free_in_time_is_said_so(paper, turn_taken, work):
    # Arrange
    pdf = paper
    # Act
    # Assert
    with pytest.raises(turns.PdfBusy):
        work(pdf)


SHOW = """
const element = (name) => ({
  name, textContent: "", children: [], dataset: {}, setAttribute() {},
  addEventListener(event, act) { this.act = act; },
  append(...more) { this.children.push(...more); },
  replaceChildren(...more) { this.children = more; this.textContent = ""; },
  closest: () => null,
});
globalThis.document = { createElement: element, getElementById: () => null, documentElement: { lang: "en" } };
globalThis.location = new URL("http://localhost/");
globalThis.window = globalThis;
let asked = 0;
globalThis.fetch = async () => (asked += 1) === 1
  ? new Response(JSON.stringify({ error: "Other PDFs are being read." }), { status: 503 })
  : new Response(JSON.stringify({ state: "complete", findings: [] }));
const { showClaimCoverage } = await import(new URL("file://" + process.argv[1]).href);
const status = element("div");
await showClaimCoverage("/api/", { setCoverage() {} }, status);
const line = status.children[0];
const button = line.children.at(-1);
const first = line.textContent;
await button.act();
process.stdout.write(JSON.stringify([first, button.name, status.textContent]));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_coverage_line_shows_the_sentence_and_offers_to_try_again():
    # Arrange
    module = PACKAGE / "_django/static/live_paper/js/claim-coverage.js"
    command = ["node", "--input-type=module", "-e", SHOW, str(module)]
    # Act
    done = subprocess.run(command, capture_output=True, text=True, timeout=PATIENCE)
    # Assert
    assert json.loads(done.stdout or "null") == [
        "Other PDFs are being read.",
        "button",
        "Coverage check · No unregistered items found (numbers written as words are not checked)",
    ], done.stderr
