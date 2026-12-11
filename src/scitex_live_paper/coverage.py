"""Locate manuscript content that may need a claim.

These are PDF layout findings, not scientific verification or claim records.

A finding is a number, figure, table or citation in the manuscript that no
registered claim covers. Most digits on a typeset page are not results, so the
scan first sets aside what the page's own structure marks as something else:

* line numbers: numbers printed outside the text column (``lineno`` margins);
* page furniture: page numbers and running headers or footers, recognised as
  lines that recur at the same height on several pages, or a lone number in
  the top or bottom band of a page;
* the provenance legend: the box that explains the marks and the line that
  credits the tool that drew them, located from the bundle's own legend text;
* links: text under an internal link (a cross-reference or a citation) or an
  external one (a URL or DOI);
* code: text set in a monospaced font;
* labels: section and list numbers, equation tags, ``Figure 2`` / ``Table 1``
  / ``Section 3.1`` style cross-references, citation markers, dates, version
  strings, identifiers such as ``E2-1`` or ``SHA-256``, and addresses.

What is left in the running text is reported. A number a claim already marks
anywhere it is printed (every occurrence the writer recorded) is covered.

Some numbers are not results and no rule can tell them apart (a level name, a
postcode, a statistic quoted from the literature). The author marks them with
scitex-writer's ``\\noclaim{...}``; the writer records where they are printed
(the anchors file's ``noclaim`` regions) and nothing inside a region is
reported.
"""

from __future__ import annotations

import re
from collections import defaultdict

from ._pdf_anchors import _valid_anchor

MAX_PDF_BYTES = 32 * 1_024 * 1_024
_MAX_PAGES = 150
_MAX_FINDINGS = 2_000
_NUMBER = re.compile(
    r"(?<![A-Za-z\d_])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*[%％])?(?![A-Za-z\d_])"
)
_REFERENCE = re.compile(
    r"\[\d+(?:\s*[,;–-]\s*\d+)*\]|\([A-Z][\w'’-]+(?:\s+et\s+al\.)?,?\s+(?:19|20)\d{2}[a-z]?\)"
)
# A caption starts with its label and number and then a separator; "Table 3
# lists ..." is a sentence that begins with a cross-reference, not a caption.
_CAPTION = re.compile(
    r"^\s*(?P<kind>Figure|Fig\.|Table|図|表)\s*S?\d+(?:\.\d+)*[a-z]?\s*(?:[.:|–—-]|\s*$)",
    re.IGNORECASE,
)
_REFERENCE_HEADING = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:references|bibliography|参考文献)\s*$",
    re.IGNORECASE,
)
_NUMBER_ONLY = re.compile(r"\s*\d{1,5}\s*")
_LABEL_WORDS = (
    r"Sections?|Secs?\.|§§?|Chapters?|Chap\.|Ch\.|Appendix|Appendices|"
    r"Figures?|Figs?\.|Tables?|Tabs?\.|Boxe?s?|Panels?|Equations?|Eqs?\.|"
    r"Algorithms?|Alg\.|Listings?|Lines?|Steps?|Notes?|Refs?\.|References?|"
    r"Supplementary\s+(?:Figures?|Tables?|Notes?|Sections?|Methods?)|"
    r"図|表|式|節"
)
_REF_ITEM = r"\(?[A-Z]?\d+(?:\.\d+)*[a-z]?\)?"
# "Section 3.1", "Sections 3.3 and 3.4", "Figs. 1-3", "Eq. (2)": labels, not values.
_CROSS_REF = re.compile(
    rf"(?<![A-Za-z])(?:{_LABEL_WORDS})\s*~?{_REF_ITEM}"
    rf"(?:\s*(?:,|and|or|&|–|—|-|to)\s*{_REF_ITEM})*"
)
# "(3)" or "(2.1a)": an equation tag or an inline list label.
_TAG = re.compile(r"\(\s*\d+(?:\.\d+)*[a-z]?\s*\)")
# Section and list numbers at the start of a line: "1. Introduction", "2) ...".
_LINE_LABEL = re.compile(r"^\s*\(?\d+(?:\.\d+)*[.)](?=\s)")
# A heading number set in bold without a trailing dot: "3.1 Recording".
_BOLD_LEAD = re.compile(r"^\s*\d+(?:\.\d+)*(?=\s)")
_MONTH = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
_DATE = re.compile(
    rf"(?<![A-Za-z])(?:{_MONTH})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MONTH})\.?,?\s+\d{{4}}"
    rf"|(?<![A-Za-z])(?:{_MONTH})\.?,?\s+\d{{4}}"
    r"|\b\d{4}-\d{1,2}(?:-\d{1,2})?\b|\b\d{4}年(?:\d{1,2}月(?:\d{1,2}日)?)?"
)
# A year in an author-year citation that is not a link: "(Smith 2020; Lee, 2021)".
_YEAR_CITATION = re.compile(
    r"\((?=[^()]*[A-Z][a-z])[^()]*?\b(?:19|20)\d{2}[a-z]?\b[^()]*\)"
    r"|et\s+al\.?,?\s+\(?(?:19|20)\d{2}[a-z]?\)?"
)
_URL_WORD = re.compile(
    r"://|^www\.|^doi:|^arxiv:|^https?|@\w|\b10\.\d{4,9}/|\.(?:com|org|net|io|ai|edu|gov)\b",
    re.IGNORECASE,
)
_VERSION_WORD = re.compile(r"^v\d+(?:\.\d+)*\S*$|^\d+(?:\.\d+){2,}\S*$", re.IGNORECASE)
_PATH_WORD = re.compile(r"[\\/][A-Za-z_]|[A-Za-z_][\\/]|_\w")
# The number is the tail of an identifier: "E2-1", "SHA-256", "level-1".
_IDENTIFIER_HEAD = re.compile(r"[A-Za-z][\w]*[-‐‑–]$")
_STRIP = "([{\"'“‘<"
_STRIP_END = ")]}\"'”’>.,;:!?"
_MONO_FONT = re.compile(
    r"mono|courier|typewriter|consol|menlo|(?:^|[+-])[a-z]*tt\d", re.IGNORECASE
)
_BOLD = 16
_MONOSPACED = 8


def _intersection_fraction(box, region):
    x0, y0, x1, y1 = box
    u0, v0, u1, v1 = region
    area = (x1 - x0) * (y1 - y0)
    if area <= 0:
        return 0.0
    width = max(0.0, min(x1, u1) - max(x0, u0))
    height = max(0.0, min(y1, v1) - max(y0, v0))
    return width * height / area


def _pdf_box(rect, page, pymupdf):
    box = pymupdf.Rect(rect) * ~page.transformation_matrix
    return list(box)


def _characters_box(chars):
    boxes = [char["bbox"] for char in chars]
    return [
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    ]


def _normalize(text):
    text = re.sub(r"[‐‑–—−-]", "-", text.lower())
    return " ".join(re.sub(r"[^\w\s-]", " ", text).split())


def _page_lines(page, pymupdf):
    """Text lines of a page: ``{"text", "chars", "bbox"}``, each char with its font."""
    raw = page.get_text(
        "rawdict", flags=pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    )
    lines = []
    for block in raw["blocks"]:
        for line in block.get("lines", []):
            chars = []
            for span in line["spans"]:
                mono = bool(span["flags"] & _MONOSPACED) or bool(
                    _MONO_FONT.search(span.get("font", ""))
                )
                bold = bool(span["flags"] & _BOLD)
                for char in span["chars"]:
                    chars.append({**char, "mono": mono, "bold": bold})
            if chars:
                text = "".join(char["c"] for char in chars)
                lines.append({"text": text, "chars": chars, "bbox": line["bbox"]})
    return lines


def _body_column(pages):
    """``(left, right)`` of the running text, from lines with substantial text."""
    lefts, rights = [], []
    for _, lines in pages:
        for line in lines:
            letters = [char for char in line["chars"] if char["c"].isalpha()]
            if len(letters) >= 20:
                lefts.append(letters[0]["bbox"][0])
                rights.append(line["bbox"][2])
    if len(lefts) < 5:
        return None
    lefts.sort()
    rights.sort()
    return lefts[len(lefts) // 20], rights[-(len(rights) // 20) - 1]


def _furniture_keys(pages):
    """Lines that recur at the same height on several pages: headers, footers, page numbers."""
    seen = defaultdict(set)
    for number, lines in pages:
        for line in lines:
            key = (
                re.sub(r"\d+", "#", line["text"].strip()),
                round(line["bbox"][1] / 2),
            )
            seen[key].add(number)
    needed = max(3, len(pages) // 4)
    return {key for key, where in seen.items() if len(where) >= needed}


def _is_furniture(line, page_height, furniture):
    top, bottom = line["bbox"][1], line["bbox"][3]
    if top < 24 or bottom > page_height - 24:
        return True
    key = (re.sub(r"\d+", "#", line["text"].strip()), round(top / 2))
    if key in furniture:
        return True
    band = 0.12 * page_height
    return bool(_NUMBER_ONLY.fullmatch(line["text"])) and (
        bottom < band or top > page_height - band
    )


def _legend_phrases(legend):
    """Normalized wording of the marks' legend and credit line, from the bundle."""
    phrases = set()
    if not isinstance(legend, dict):
        return phrases
    for entry in legend.get("statuses") or ():
        if isinstance(entry, dict):
            for key in ("label", "meaning"):
                if isinstance(entry.get(key), str):
                    phrases.add(_normalize(entry[key]))
    attribution = legend.get("attribution")
    if isinstance(attribution, dict) and isinstance(attribution.get("text"), str):
        phrases.add(_normalize(attribution["text"]))
    return {phrase for phrase in phrases if len(phrase) >= 12}


def _legend_regions(page, lines, phrases):
    """Boxes on this page that hold the provenance legend or its credit line."""
    if not phrases:
        return []
    matched = []
    for line in lines:
        text = _normalize(line["text"])
        if len(text) < 12:
            continue
        for phrase in phrases:
            head = phrase[:40]
            if head in text or (len(text) >= 20 and text in phrase):
                matched.append(tuple(line["bbox"]))
                break
    if not matched:
        return []
    regions = list(matched)
    for drawing in page.get_drawings():
        frame = drawing.get("rect")
        if frame is None or frame.width < 40 or frame.height < 20:
            continue
        frame = tuple(frame)
        inside = [box for box in matched if _intersection_fraction(box, frame) >= 0.9]
        if len(inside) >= 2 and frame not in regions:
            regions.append(frame)
    return regions


def _spans(pattern, text):
    return [(match.start(), match.end()) for match in pattern.finditer(text)]


def _word(text, start, end):
    left = start
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    right = end
    while right < len(text) and not text[right].isspace():
        right += 1
    return text[left:right].lstrip(_STRIP).rstrip(_STRIP_END)


def _not_a_value(text, match, chars, labels):
    """Why the number at ``match`` is a label rather than a value, else ``None``."""
    start, end = match.span()
    if all(char["mono"] for char in chars[start:end]):
        return "code"
    if any(a <= start and end <= b for a, b in labels):
        return "label"
    if _IDENTIFIER_HEAD.search(text[:start]):
        return "identifier"
    word = _word(text, start, end)
    if _URL_WORD.search(word):
        return "url"
    if _VERSION_WORD.match(word) or re.search(
        r"(?i)\bv(?:ersion)?\.?\s*$", text[:start]
    ):
        return "version"
    if _PATH_WORD.search(word):
        return "identifier"
    return None


def _text_candidates(context):
    """Numbers, citation markers and captions on one page that may need a claim."""
    page, lines, references_started = context["page"], context["lines"], context["refs"]
    column = context["column"]
    height = page.rect.height
    previous = ""
    for line in lines:
        text, chars = line["text"], line["chars"]
        # The text line before this one (margin numbers have no letters).
        before = previous
        if any(char.isalpha() for char in text):
            previous = text
        if _REFERENCE_HEADING.fullmatch(text):
            references_started = True
        if references_started or _is_furniture(line, height, context["furniture"]):
            continue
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
        lead = _LINE_LABEL.match(text)
        if lead:
            labels.append(lead.span())
        lead = _BOLD_LEAD.match(text)
        if lead and all(
            char["bold"] for char in chars[lead.start() : lead.end()] if char["c"].isdigit()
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


def _anchor_boxes(claim):
    """Every printed box of a claim: its anchor and each recorded occurrence."""
    anchor = claim.extras.get("anchor")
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


def _scan(pdf, anchors, citation_keys, legend, noclaim=()):
    import pymupdf

    by_page = defaultdict(list)
    for page, kind, box in anchors:
        by_page[page].append((kind, box))
    unclaimed = defaultdict(list)
    for region in noclaim:
        if _valid_anchor(region):
            unclaimed[region["page"]].append(tuple(region["bbox"]))
    phrases = _legend_phrases(legend)
    findings = []
    with pymupdf.open(stream=pdf, filetype="pdf") as paper:
        checked_pages = min(len(paper), _MAX_PAGES)
        complete = checked_pages == len(paper)
        pages = [
            (page.number + 1, _page_lines(page, pymupdf))
            for page in paper.pages(stop=checked_pages)
        ]
        context = {
            "column": _body_column(pages),
            "furniture": _furniture_keys(pages),
            "refs": False,
        }
        for page, (number, lines) in zip(paper.pages(stop=checked_pages), pages):
            images = page.get_image_info()
            candidates = list(_figure_candidates(images, page.rect.get_area()))
            tables = page.find_tables().tables
            if not "".join(line["text"] for line in lines).strip() and images:
                complete = False
            links = [
                (link, _link_name(paper, link))
                for link in page.get_links()
                if link.get("kind") in (1, 2, 3, 4, 5)
            ]
            context.update(
                page=page, lines=lines, legend=_legend_regions(page, lines, phrases)
            )
            text_candidates = list(_text_candidates(context))
            table_numbers = defaultdict(list)
            for kind, label, rect in text_candidates:
                if kind != "number":
                    continue
                for index, table in enumerate(tables):
                    if _intersection_fraction(rect, table.bbox) >= 0.65:
                        table_numbers[index].append(rect)
            regions = [("table", "Table", table.bbox) for table in tables]
            regions += candidates
            for kind, label, rect in text_candidates:
                if kind in {"figure", "table"} and _caption_has_region(kind, regions):
                    continue
                if any(
                    _intersection_fraction(rect, link["from"]) >= 0.5
                    for link, _ in links
                ):
                    continue  # a cross-reference, citation, URL or DOI
                if kind == "number" and any(
                    _intersection_fraction(rect, table.bbox) >= 0.65 for table in tables
                ):
                    continue  # judged with its table below
                candidates.append((kind, label, rect))
            for index, table in enumerate(tables):
                cells = [
                    rect
                    for rect in table_numbers[index]
                    if not _covered_by_claim(
                        "number", _pdf_box(rect, page, pymupdf), by_page[number]
                    )
                    and not _not_a_claim(
                        _pdf_box(rect, page, pymupdf), unclaimed[number]
                    )
                ]
                if cells:  # a table with values no claim marks
                    candidates.append(("table", "Table", table.bbox))
            if citation_keys:
                candidates.extend(
                    ("reference", name.removeprefix("cite."), link["from"])
                    for link, name in links
                    if isinstance(name, str)
                    and name.startswith("cite.")
                    and name not in citation_keys
                )
            for kind, label, rect in candidates:
                box = _pdf_box(rect, page, pymupdf)
                if not _valid_anchor({"page": number, "bbox": box}):
                    continue
                if _covered_by_claim(kind, box, by_page[number]):
                    continue
                if _not_a_claim(box, unclaimed[number]):
                    continue
                findings.append(
                    {"kind": kind, "page": number, "bbox": box, "label": label[:160]}
                )
                if len(findings) >= _MAX_FINDINGS:
                    return {
                        "state": "partial",
                        "pages_checked": number,
                        "findings": findings,
                    }
    return {
        "state": "complete" if complete else "partial",
        "pages_checked": checked_pages,
        "findings": findings,
    }


def scan_coverage(pdf: bytes, claims, citations=(), legend=None, noclaim=()):
    """Return candidate findings from the already authorized manuscript bytes.

    ``citations`` are the bundle's registered citations: when there are any, a
    citation link whose key is not among them is reported. ``legend`` is the
    bundle's marks legend (``read_claim_legend``): its box and credit line in
    the PDF are not manuscript content. ``noclaim`` are the regions the author
    marked as not claims (``Bundle.pdf_noclaim``: ``[{"page", "bbox"}]`` in
    PDF points from the bottom-left corner); nothing inside them is reported.
    """
    if not pdf or len(pdf) > MAX_PDF_BYTES:
        return {"state": "unavailable", "findings": []}
    anchors = [
        (page, claim.claim_type, box)
        for claim in claims
        for page, box in _anchor_boxes(claim)
    ]
    cite_keys = {
        f"cite.{entry['cite_key']}" for entry in citations if entry.get("cite_key")
    }
    try:
        return _scan(pdf, anchors, cite_keys, legend, noclaim)
    except (ImportError, OSError, RuntimeError, ValueError):
        return {"state": "unavailable", "findings": []}
