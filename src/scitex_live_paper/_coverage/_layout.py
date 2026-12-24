"""Reading a PDF page for the coverage scan: lines, column, furniture, legend."""

from __future__ import annotations

import re
from collections import defaultdict

from ._text import (
    _ABSTRACT_RUN_IN,
    _AFFILIATION,
    _BODY_HEADING,
    _BOLD,
    _MONO_FONT,
    _MONOSPACED,
    _NUMBER_ONLY,
    _SECTION_NUMBER,
    _SECTION_NUMBER_ONLY,
)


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
    for index, block in enumerate(raw["blocks"]):
        for line in block.get("lines", []):
            chars = []
            for span in line["spans"]:
                mono = bool(span["flags"] & _MONOSPACED) or bool(
                    _MONO_FONT.search(span.get("font", ""))
                )
                bold = bool(span["flags"] & _BOLD)
                for char in span["chars"]:
                    chars.append(
                        {**char, "mono": mono, "bold": bold, "size": span["size"]}
                    )
            if chars:
                text = "".join(char["c"] for char in chars)
                lines.append(
                    {"text": text, "chars": chars, "bbox": line["bbox"], "block": index}
                )
    return lines


def _is_heading(line):
    """A short line set wholly in bold: a section heading."""
    letters = [char for char in line["chars"] if char["c"].isalpha()]
    text = line["text"].strip()
    return (
        len(letters) >= 3
        and len(text) <= 80
        and not text.startswith("[")
        and all(char["bold"] for char in letters)
    )


def _front_matter_end(pages):
    """``(page, top)`` of the first body heading: an abstract, an introduction
    or any numbered section heading ("1. Methods").

    Without one, front matter is the first page.
    """
    for number, lines in pages:
        for line in lines:
            if (
                _BODY_HEADING.fullmatch(line["text"])
                or _ABSTRACT_RUN_IN.match(line["text"])
                or (_is_heading(line) and _SECTION_NUMBER.match(line["text"]))
            ):
                return number, line["bbox"][1]
    return 2, 0.0


def _affiliation_blocks(lines, number, front_end):
    """Text blocks above the body that name an institution: their numbers are addresses."""
    blocks = defaultdict(str)
    for line in lines:
        if (number, line["bbox"][1]) < front_end:
            blocks[line["block"]] += " " + line["text"]
    return {block for block, text in blocks.items() if _AFFILIATION.search(text)}


def _raised(chars, start, end):
    """The digits ``chars[start:end]`` are set small above the line: a superscript."""
    printed = [char for char in chars if char["c"].strip()]
    if not printed:
        return False
    sizes = sorted(char["size"] for char in printed)
    body = sizes[len(sizes) // 2]
    baselines = sorted(char["origin"][1] for char in printed if char["size"] == body)
    baseline = baselines[len(baselines) // 2]
    digits = [char for char in chars[start:end] if char["c"].isdigit()]
    return bool(digits) and all(
        char["size"] <= 0.8 * body and char["origin"][1] < baseline - 0.2 * body
        for char in digits
    )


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


def _section_number_lines(lines):
    """Indexes of section numbers a PDF holds as a line of their own.

    LaTeX sets a wide space between "3" and "Results", and a PDF reader then
    returns two lines. The number is bold like its title and stands left of it on
    the same baseline.
    """
    headings = [line["bbox"] for line in lines if _is_heading(line)]
    found = set()
    for index, line in enumerate(lines):
        if not _SECTION_NUMBER_ONLY.fullmatch(line["text"]):
            continue
        if not all(char["bold"] for char in line["chars"] if char["c"].strip()):
            continue
        x1, top, bottom = line["bbox"][2], line["bbox"][1], line["bbox"][3]
        height = bottom - top
        if any(
            0 <= title[0] - x1 <= 4 * height
            and abs(title[1] - top) <= 0.3 * height
            and abs(title[3] - bottom) <= 0.3 * height
            for title in headings
        ):
            found.add(index)
    return found


def _page_number_lines(lines, page_height, column):
    """Indexes of lone numbers that open or close a page: its page number.

    A short paper has too few pages for a page number to recur
    (:func:`_furniture_keys`). It is the outermost line of the page's text, in the
    outer fifth, and set apart from the text by more than its own height.
    """

    def in_column(line):
        left, right = line["bbox"][0], line["bbox"][2]
        return column is None or (right > column[0] and left < column[1])

    printed = [
        (line["bbox"][1], line["bbox"][3], index)
        for index, line in enumerate(lines)
        if line["text"].strip() and in_column(line)
    ]
    found = set()
    for top, bottom, index in printed:
        if not _NUMBER_ONLY.fullmatch(lines[index]["text"]):
            continue
        others = [(t, b) for t, b, other in printed if other != index]
        gap = 1.5 * (bottom - top)
        if top > 0.8 * page_height and all(b <= top - gap for _t, b in others):
            found.add(index)
        elif bottom < 0.2 * page_height and all(t >= bottom + gap for t, _b in others):
            found.add(index)
    return found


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
    page_area = page.rect.width * page.rect.height
    for drawing in page.get_drawings():
        frame = drawing.get("rect")
        if frame is None or frame.width < 40 or frame.height < 20:
            continue
        if frame.width * frame.height > 0.8 * page_area:
            continue  # the page's own background (a dark PDF), not the legend's box
        frame = tuple(frame)
        inside = [box for box in matched if _intersection_fraction(box, frame) >= 0.9]
        if len(inside) >= 2 and frame not in regions:
            regions.append(frame)
    return regions
