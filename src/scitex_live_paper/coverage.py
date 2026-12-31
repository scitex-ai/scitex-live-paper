"""Locate manuscript content that may need a claim.

These are PDF layout findings, not scientific verification or claim records.

A finding is a number, figure, table or citation in the manuscript that no
registered claim covers. Most digits on a typeset page are not results, so the
scan first sets aside what the page's own structure marks as something else:

* line numbers: numbers printed outside the text column (``lineno`` margins);
* page furniture: page numbers and running headers or footers, recognised as
  lines that recur at the same height on several pages, a lone number in
  the top or bottom band of a page, or one that opens or closes a page, set
  apart from its text;
* the provenance legend: the box that explains the marks and the line that
  credits the tool that drew them, located from the bundle's own legend text;
* links: text under an internal link (a cross-reference or a citation) or an
  external one (a URL or DOI);
* code: text set in a monospaced font;
* labels: section and list numbers (also a section number that the PDF holds
  as a line of its own beside its title), equation tags, ``Figure 2`` / ``Table 1``
  / ``Section 3.1`` style cross-references, citation markers, dates, version
  strings, identifiers such as ``E2-1`` or ``SHA-256``, and addresses;
* conventions: the confidence level of an interval (the ``95%`` of ``95% CI``);
* superscripts: footnote markers and exponents, set small and raised (the
  ``-3`` of ``10^-3``; the base is still judged as a number);
* front matter: the affiliation blocks above the abstract or introduction
  (street numbers, postcodes);
* manuscript statistics: a word-count line such as ``6 figures, 4 tables and
  4,321 words``;
* the bibliography: from the references heading to the next heading, so
  back matter after it (tables, figure captions) is scanned again.

What is left in the running text is reported. A number a claim already marks
anywhere it is printed (every occurrence the writer recorded) is covered.

Some numbers are not results and no rule can tell them apart (a level name, a
postcode, a statistic quoted from the literature). The author marks them with
scitex-writer's ``\\noclaim{...}``; the writer records where they are printed
(the anchors file's ``noclaim`` regions) and nothing inside a region is
reported.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import defaultdict

from scitex_sdk import turns

from ._coverage._layout import (
    _affiliation_blocks,
    _body_column,
    _characters_box,
    _front_matter_end,
    _furniture_keys,
    _intersection_fraction,
    _is_furniture,
    _is_heading,
    _legend_phrases,
    _legend_regions,
    _page_lines,
    _page_number_lines,
    _pdf_box,
    _raised,
    _section_number_lines,
)
from ._coverage._text import (
    _BOLD_LEAD,
    _CAPTION,
    _CONFIDENCE,
    _CROSS_REF,
    _DATE,
    _IDENTIFIER_HEAD,
    _LINE_LABEL,
    _NUMBER,
    _REFERENCE,
    _REFERENCE_HEADING,
    _TAG,
    _YEAR_CITATION,
    _not_a_value,
    _part_counts,
    _spans,
)
from ._pdf_anchors import _valid_anchor

MAX_PDF_BYTES = 32 * 1_024 * 1_024
_MAX_PAGES = 150
_MAX_FINDINGS = 2_000
#: How long the scan keeps others from reading PDFs before it lets them in.
_TURN_SECONDS = 0.5


def _table_box(table):
    """A found table's box: the union of its cells.

    PyMuPDF's ``table.bbox`` can reach past the table's right edge and up over
    its caption; the cells are where its values are printed.
    """
    cells = [cell for cell in table.cells if cell]
    if not cells:
        return tuple(table.bbox)
    return (
        min(c[0] for c in cells),
        min(c[1] for c in cells),
        max(c[2] for c in cells),
        max(c[3] for c in cells),
    )


def _needs_tables(text_candidates, page, pymupdf, anchors, unclaimed):
    """Whether this page's tables can change what the scan reports.

    Table detection is the scan's dearest step (with PyMuPDF's optional
    layout model installed, a tenth of a second or more per page). A table
    matters only for a number no claim covers (it is judged with its table)
    and for a table caption (reported unless its table is); on a page with
    neither, every number is covered whether or not it sits in a table, so
    the result is the same without looking for tables.
    """
    for kind, _label, rect in text_candidates:
        if kind == "table":
            return True
        if kind == "number":
            box = _pdf_box(rect, page, pymupdf)
            if not _covered_by_claim(kind, box, anchors) and not _not_a_claim(
                box, unclaimed
            ):
                return True
    return False


def _text_candidates(context):
    """Numbers, citation markers and captions on one page that may need a claim."""
    page, lines, references_started = context["page"], context["lines"], context["refs"]
    column = context["column"]
    height = page.rect.height
    addresses = _affiliation_blocks(lines, page.number + 1, context["front_end"])
    labels_apart = _section_number_lines(lines) | _page_number_lines(
        lines, height, column
    )
    previous = ""
    for position, line in enumerate(lines):
        if position in labels_apart:
            continue  # a section number apart from its title, or a page number
        text, chars = line["text"], line["chars"]
        # The text line before this one (margin numbers have no letters).
        before = previous
        if any(char.isalpha() for char in text):
            previous = text
        if _REFERENCE_HEADING.fullmatch(text):
            references_started = True
            continue
        if references_started and _is_heading(line):
            references_started = False  # the bibliography ends at the next heading
        if references_started or _is_furniture(line, height, context["furniture"]):
            continue
        if line["block"] in addresses:
            continue  # an affiliation: street numbers and postcodes
        if any(
            _intersection_fraction(tuple(line["bbox"]), region) >= 0.6
            for region in context["legend"]
        ):
            continue
        caption = _CAPTION.match(text)
        if caption:
            kind = "table" if caption["kind"].lower() in {"table", "表"} else "figure"
            yield kind, text.strip(), _characters_box(chars[: caption.end()])
            continue
        labels = []
        for pattern in (_REFERENCE, _CROSS_REF, _TAG, _DATE, _YEAR_CITATION):
            labels += _spans(pattern, text)
        labels += _part_counts(text)
        # "(95%" can end a line with "CI" opening the next one.
        following = next(
            (later["text"] for later in lines[position + 1 :] if later["text"].strip()),
            "",
        )
        labels += [
            span
            for span in _spans(_CONFIDENCE, text + " " + following.lstrip()[:24])
            if span[0] < len(text)
        ]
        lead = _LINE_LABEL.match(text)
        if lead:
            labels.append(lead.span())
        lead = _BOLD_LEAD.match(text)
        if lead and all(
            char["bold"]
            for char in chars[lead.start() : lead.end()]
            if char["c"].isdigit()
        ):
            labels.append(lead.span())
        for match in _NUMBER.finditer(text):
            # The digits only: a claim mark covers "95", not the "%" after it.
            digits = len(match[0].rstrip("%％   "))
            box = _characters_box(chars[match.start() : match.start() + digits])
            if column and (box[2] <= column[0] - 0.5 or box[0] >= column[1] + 0.5):
                continue  # a line number in the margin
            if _not_a_value(text, match, chars, labels):
                continue
            if _raised(chars, match.start(), match.end()):
                continue  # a footnote marker or an exponent
            if not text[: match.start()].strip() and _IDENTIFIER_HEAD.search(
                before.rstrip()
            ):
                continue  # "E5-" ends the previous line: an identifier broken in two
            yield "number", match[0], box
    context["refs"] = references_started


def _figure_candidates(images, page_area):
    for image in images:
        box = image["bbox"]
        width, height = box[2] - box[0], box[3] - box[1]
        if (
            image["width"] >= 64
            and image["height"] >= 64
            and width >= 80
            and height >= 36
            and width * height < 0.85 * page_area
        ):
            yield "figure", "Figure image", box


def _caption_has_region(kind, regions):
    """A figure or table caption on a page that also shows that kind of region.

    The region is reported (or covered) itself, so its caption is not a second
    finding, however far from it LaTeX placed the caption.
    """
    return any(region_kind == kind for region_kind, _, _ in regions)


def _covered_by_claim(kind, box, anchors):
    for claim_kind, registered in anchors:
        if kind == "reference" and claim_kind != "citation":
            continue
        if kind in {"figure", "table"} and claim_kind != kind:
            continue
        if _intersection_fraction(box, registered) >= 0.65:
            if (
                kind not in {"figure", "table"}
                or _intersection_fraction(registered, box) >= 0.30
            ):
                return True
    return False


def _link_name(paper, link):
    name = link.get("nameddest")
    if not name and link.get("xref", 0) > 0:
        for key in ("A/D", "Dest"):
            kind, value = paper.xref_get_key(link["xref"], key)
            if kind == "string":
                return value
            if kind == "name":
                return value.lstrip("/")
    return name


#: ``Claim.extras`` key of a claim's place in each bundle PDF.
_ANCHOR_KEYS = {"manuscript": "anchor", "supplementary": "supplementary_anchor"}


def _anchor_boxes(claim, document="manuscript"):
    """Every printed box of a claim in *document*: its anchor and each occurrence."""
    anchor = claim.extras.get(_ANCHOR_KEYS[document])
    if not _valid_anchor(anchor):
        return []
    boxes = [(anchor["page"], tuple(anchor["bbox"]))]
    for key in ("occurrences", "rects"):
        for placed in anchor.get(key) or ():
            if _valid_anchor(placed):
                boxes.append((placed["page"], tuple(placed["bbox"])))
    return boxes


def _not_a_claim(box, regions):
    """The finding lies inside a region the author marked as not a claim."""
    return any(_intersection_fraction(box, region) >= 0.65 for region in regions)


def _pdf_engine():
    try:
        import pymupdf
    except ImportError as error:
        raise ImportError("Install scitex-live-paper[pdf] to scan PDF coverage.") from error
    return pymupdf


def _some_pages(pdf, first, stop, work):
    """Call ``work(paper, index)`` from page *first* on; the page to go on with.

    One turn (:func:`scitex_sdk.turns.pdf`) is at least one page and then goes on
    for :data:`_TURN_SECONDS`, or as long as opening took: a damaged file is
    repaired each time it is opened. ``work`` returns plain data only, and so
    does this function: no PyMuPDF object may outlive the turn.
    """
    pymupdf = _pdf_engine()

    begun = time.monotonic()
    with pymupdf.open(stream=pdf, filetype="pdf") as paper:
        opened = time.monotonic()
        until = opened + max(_TURN_SECONDS, opened - begun)
        for index in range(first, stop):
            if work(paper, index) is False:
                return stop
            if time.monotonic() >= until:
                return index + 1
    return stop


def _in_turns(pdf, stop, work):
    """:func:`_some_pages` for all pages, with room for others between two turns."""
    index = 0
    while index < stop:
        with turns.pdf():
            index = _some_pages(pdf, index, stop, work)


def _page_count(pdf):
    pymupdf = _pdf_engine()

    with pymupdf.open(stream=pdf, filetype="pdf") as paper:
        return len(paper)


def _lines_of(paper, index):
    pymupdf = _pdf_engine()

    return _page_lines(paper[index], pymupdf)


def _page_findings(paper, index, lines, context, anchors, unclaimed, citation_keys):
    """``(findings, readable, refs)`` of one page.

    ``readable`` is false for a page that is only a picture. ``refs`` is whether
    the bibliography goes on after this page.
    """
    pymupdf = _pdf_engine()

    page = paper[index]
    images = page.get_image_info()
    candidates = list(_figure_candidates(images, page.rect.get_area()))
    readable = bool("".join(line["text"] for line in lines).strip() or not images)
    links = [
        (link, _link_name(paper, link))
        for link in page.get_links()
        if link.get("kind") in (1, 2, 3, 4, 5)
    ]
    # A context of its own: the shared one must not keep the page.
    context = {
        **context,
        "page": page,
        "lines": lines,
        "legend": _legend_regions(page, lines, context["phrases"]),
    }
    text_candidates = list(_text_candidates(context))
    tables = (
        [_table_box(table) for table in page.find_tables().tables]
        if _needs_tables(text_candidates, page, pymupdf, anchors, unclaimed)
        else []
    )
    table_numbers = defaultdict(list)
    for kind, label, rect in text_candidates:
        if kind != "number":
            continue
        for number, table in enumerate(tables):
            if _intersection_fraction(rect, table) >= 0.65:
                table_numbers[number].append(rect)
    regions = [("table", "Table", table) for table in tables]
    regions += candidates
    for kind, label, rect in text_candidates:
        if kind in {"figure", "table"} and _caption_has_region(kind, regions):
            continue
        if any(_intersection_fraction(rect, link["from"]) >= 0.5 for link, _ in links):
            continue  # a cross-reference, citation, URL or DOI
        if kind == "number" and any(
            _intersection_fraction(rect, table) >= 0.65 for table in tables
        ):
            continue  # judged with its table below
        candidates.append((kind, label, rect))
    for number, table in enumerate(tables):
        cells = [
            rect
            for rect in table_numbers[number]
            if not _covered_by_claim("number", _pdf_box(rect, page, pymupdf), anchors)
            and not _not_a_claim(_pdf_box(rect, page, pymupdf), unclaimed)
        ]
        if cells:  # a table with values no claim marks
            candidates.append(("table", "Table", table))
    if citation_keys:
        candidates.extend(
            ("reference", name.removeprefix("cite."), link["from"])
            for link, name in links
            if isinstance(name, str)
            and name.startswith("cite.")
            and name not in citation_keys
        )
    findings = []
    for kind, label, rect in candidates:
        box = _pdf_box(rect, page, pymupdf)
        if not _valid_anchor({"page": index + 1, "bbox": box}):
            continue
        if _covered_by_claim(kind, box, anchors):
            continue
        if _not_a_claim(box, unclaimed):
            continue
        findings.append(
            {"kind": kind, "page": index + 1, "bbox": box, "label": label[:160]}
        )
    return findings, readable, context["refs"]


def _scan(pdf, anchors, citation_keys, legend, noclaim=()):
    by_page = defaultdict(list)
    for page, kind, box in anchors:
        by_page[page].append((kind, box))
    unclaimed = defaultdict(list)
    for region in noclaim:
        if _valid_anchor(region):
            unclaimed[region["page"]].append(tuple(region["bbox"]))
    with turns.pdf():
        page_count = _page_count(pdf)
    checked_pages = min(page_count, _MAX_PAGES)
    pages = []
    _in_turns(
        pdf,
        checked_pages,
        lambda paper, index: pages.append((index + 1, _lines_of(paper, index))),
    )
    context = {
        "column": _body_column(pages),
        "furniture": _furniture_keys(pages),
        "front_end": _front_matter_end(pages),
        "phrases": _legend_phrases(legend),
        "refs": False,
    }
    result = {
        "state": "complete" if checked_pages == page_count else "partial",
        "pages_checked": checked_pages,
        "findings": [],
    }

    def scan_page(paper, index):
        number, lines = pages[index]
        findings, readable, context["refs"] = _page_findings(
            paper,
            index,
            lines,
            context,
            by_page[number],
            unclaimed[number],
            citation_keys,
        )
        result["findings"] += findings
        if not readable:
            result["state"] = "partial"
        if len(result["findings"]) >= _MAX_FINDINGS:
            del result["findings"][_MAX_FINDINGS:]
            result.update(state="partial", pages_checked=number)
            return False

    _in_turns(pdf, checked_pages, scan_page)
    return result


def scan_coverage(
    pdf: bytes, claims, citations=(), legend=None, noclaim=(), document="manuscript"
):
    """Return candidate findings from the already authorized manuscript bytes.

    ``document`` names which bundle PDF *pdf* is (``manuscript`` or
    ``supplementary``): a claim covers what it marks in that PDF only
    (``extras["anchor"]`` or ``extras["supplementary_anchor"]``).

    ``citations`` are the bundle's registered citations: when there are any, a
    citation link whose key is not among them is reported. ``legend`` is the
    bundle's marks legend (``read_claim_legend``): its box and credit line in
    the PDF are not manuscript content. ``noclaim`` are the regions the author
    marked as not claims (``Bundle.pdf_noclaim``: ``[{"page", "bbox"}]`` in
    PDF points from the bottom-left corner); nothing inside them is reported.

    PyMuPDF does not support threads, so the scan takes the process's turn for
    PDFs, a few pages at a time. Raises ``scitex_sdk.turns.PdfBusy`` (503) when
    the turn is not free in time.
    """
    if not pdf or len(pdf) > MAX_PDF_BYTES:
        return {"state": "unavailable", "findings": []}
    anchors, cite_keys = _scan_inputs(claims, citations, document)
    try:
        return _scan(pdf, anchors, cite_keys, legend, noclaim)
    except (ImportError, OSError, RuntimeError, ValueError):
        return {"state": "unavailable", "findings": []}


def coverage_key(
    pdf: bytes, claims, citations=(), legend=None, noclaim=(), document="manuscript"
) -> str:
    """A digest of everything :func:`scan_coverage` reads, for caching its result.

    It covers the PDF bytes, every claim's printed boxes and type (from
    ``claims.json`` and the PDF anchors file), the registered citation keys,
    the legend, the not-a-claim regions, and the versions of this package and
    of PyMuPDF, so a changed input or an upgraded scan never reuses a result.
    """
    from importlib.metadata import PackageNotFoundError, version

    def installed(name):
        try:
            return version(name)
        except PackageNotFoundError:
            return None

    anchors, cite_keys = _scan_inputs(claims, citations, document)
    inputs = {
        "document": document,
        "scan": [installed("scitex-live-paper"), installed("pymupdf")],
        "anchors": sorted(anchors, key=repr),
        "citations": sorted(cite_keys),
        "legend": legend,
        "noclaim": list(noclaim),
    }
    digest = hashlib.sha256(pdf)
    digest.update(json.dumps(inputs, sort_keys=True, default=repr).encode())
    return digest.hexdigest()


def _scan_inputs(claims, citations, document="manuscript"):
    anchors = [
        (page, claim.claim_type, box)
        for claim in claims
        for page, box in _anchor_boxes(claim, document)
    ]
    cite_keys = {
        f"cite.{entry['cite_key']}" for entry in citations if entry.get("cite_key")
    }
    return anchors, cite_keys
