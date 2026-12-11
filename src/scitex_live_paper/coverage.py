"""Locate manuscript content that may need a claim.

These are PDF layout findings, not scientific verification or claim records.
"""

from __future__ import annotations

import re
from collections import defaultdict

from ._pdf_anchors import _valid_anchor

MAX_PDF_BYTES = 32 * 1024 * 1024
_MAX_PAGES = 150
_MAX_FINDINGS = 2000
_NUMBER = re.compile(
    r"(?<![A-Za-z\d_])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*[%％])?(?![A-Za-z\d_])"
)
_REFERENCE = re.compile(
    r"\[\d+(?:\s*[,;–-]\s*\d+)*\]|\([A-Z][\w'’-]+(?:\s+et\s+al\.)?,?\s+(?:19|20)\d{2}[a-z]?\)"
)
_CAPTION = re.compile(
    r"^\s*(?P<kind>Figure|Fig\.|Table|図|表)\s*\d+(?:\.\d+)*", re.IGNORECASE
)
_REFERENCE_HEADING = re.compile(
    r"^\s*(?:references|bibliography|参考文献)\s*$", re.IGNORECASE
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


def _text_candidates(page, references_started, pymupdf):
    raw = page.get_text(
        "rawdict", flags=pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    )
    for block in raw["blocks"]:
        for line in block.get("lines", []):
            chars = [char for span in line["spans"] for char in span["chars"]]
            if not chars:
                continue
            text = "".join(char["c"] for char in chars)
            if _REFERENCE_HEADING.fullmatch(text):
                references_started = True
            if (
                references_started
                or line["bbox"][1] < 24
                or line["bbox"][3] > page.rect.height - 24
            ):
                continue
            caption = _CAPTION.match(text)
            if caption:
                kind = (
                    "table" if caption["kind"].lower() in {"table", "表"} else "figure"
                )
                yield kind, text.strip(), _characters_box(chars[: caption.end()])
                continue
            references = list(_REFERENCE.finditer(text))
            for match in references:
                yield "reference", match[0], _characters_box(
                    chars[match.start() : match.end()]
                )
            for match in _NUMBER.finditer(text):
                if not any(
                    ref.start() <= match.start() < ref.end() for ref in references
                ):
                    yield "number", match[0], _characters_box(
                        chars[match.start() : match.end()]
                    )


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


def _caption_has_region(kind, caption, regions):
    left, top, right, bottom = caption
    return any(
        region_kind == kind
        and min(right, x1) > max(left, x0)
        and (0 <= top - y1 <= 42 or 0 <= y0 - bottom <= 42)
        for region_kind, _, (x0, y0, x1, y1) in regions
    )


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


def _citation_links(paper, page):
    for link in page.get_links():
        name = link.get("nameddest")
        if not name and link.get("xref", 0) > 0:
            for key in ("A/D", "Dest"):
                kind, value = paper.xref_get_key(link["xref"], key)
                if kind == "string":
                    name = value
                    break
                if kind == "name":
                    name = value.lstrip("/")
                    break
        if isinstance(name, str) and name.startswith("cite."):
            yield name, link["from"]


def _scan(pdf, anchors, citation_keys):
    import pymupdf

    by_page = defaultdict(list)
    for page, kind, box in anchors:
        by_page[page].append((kind, box))
    findings = []
    with pymupdf.open(stream=pdf, filetype="pdf") as paper:
        checked_pages = min(len(paper), _MAX_PAGES)
        complete = checked_pages == len(paper)
        references_started = False
        for page in paper.pages(stop=checked_pages):
            number = page.number + 1
            images = page.get_image_info()
            candidates = list(_figure_candidates(images, page.rect.get_area()))
            tables = page.find_tables().tables
            candidates += [("table", "Table", table.bbox) for table in tables]
            body = page.get_text().strip()
            if not body and images:
                complete = False
            text_candidates = list(_text_candidates(page, references_started, pymupdf))
            references_started = references_started or any(
                _REFERENCE_HEADING.fullmatch(line) for line in body.splitlines()
            )
            links = list(_citation_links(paper, page))
            regions = tuple(candidates)
            for kind, label, rect in text_candidates:
                if kind in {"figure", "table"} and _caption_has_region(
                    kind, rect, regions
                ):
                    continue
                if kind == "number" and any(
                    _intersection_fraction(rect, table.bbox) >= 0.65 for table in tables
                ):
                    continue
                if kind in {"number", "reference"} and any(
                    _intersection_fraction(rect, link) >= 0.5 for _, link in links
                ):
                    continue
                candidates.append((kind, label, rect))
            candidates.extend(
                ("reference", name.removeprefix("cite."), box)
                for name, box in links
                if name not in citation_keys
            )
            for kind, label, rect in candidates:
                box = _pdf_box(rect, page, pymupdf)
                if not _valid_anchor({"page": number, "bbox": box}):
                    continue
                if _covered_by_claim(kind, box, by_page[number]):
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


def scan_coverage(pdf: bytes, claims, citations=()):
    """Return candidate findings from the already authorized manuscript bytes."""
    if not pdf or len(pdf) > MAX_PDF_BYTES:
        return {"state": "unavailable", "findings": []}
    anchors = []
    for claim in claims:
        anchor = claim.extras.get("anchor")
        if _valid_anchor(anchor):
            anchors.append((anchor["page"], claim.claim_type, tuple(anchor["bbox"])))
    cite_keys = {
        f"cite.{entry['cite_key']}" for entry in citations if entry.get("cite_key")
    }
    try:
        return _scan(pdf, anchors, cite_keys)
    except (ImportError, OSError, RuntimeError, ValueError):
        return {"state": "unavailable", "findings": []}
