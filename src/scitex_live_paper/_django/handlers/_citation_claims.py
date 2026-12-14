"""Citation claims, read from the request's bundle (``claims.json`` ``citations``).

A citation is its own kind of claim: its source is the cited work. The claim
registry that wrote ``claims.json`` (schema 1.7 and later) lists them apart
from the data claims, each with ``claim_type: "citation"``, its state
(verified / suspect / failed), the formatted reference, the DOI and the
registry's resolution record (which fields of the entry match the resolved
record). The reader only shows them; it never resolves anything itself and
never imports the registry.

Only well-formed values pass: strings are bounded, links must be plain https
addresses, and anything unrecognised is dropped. A bundle without citations
(an older registry, or none cited) yields ``{"items": [], ...}`` and the
reader shows no Citations tab.
"""

from __future__ import annotations

import json
import re

from .._evidence_files import ResourceError, ResourceReader

__all__ = ["CITATION_STATES", "read_citation_claims"]

#: The states a citation is shown in; ``exception``: an author vouched for a
#: reference no lookup finds (the reason is shown), never "verified".
CITATION_STATES = ("verified", "suspect", "failed", "exception")

_HTTPS = re.compile(r"^https://[^\s\"'<>]{1,500}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_FIELDS = ("title", "authors", "year")
_LIMIT = 8_388_608


def _text(value, limit: int = 500):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return str(value)
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    return text[:limit] if text else None


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _match(value):
    return value if isinstance(value, bool) else None


def _fields(raw) -> list[dict]:
    """The field-by-field comparison, in a fixed order (title, authors, year)."""
    if not isinstance(raw, dict):
        return []
    out = []
    for name in _FIELDS:
        entry = raw.get(name)
        if not isinstance(entry, dict):
            continue
        out.append(
            {
                "field": name,
                "entry": _text(entry.get("entry")),
                "source": _text(entry.get("source")),
                "match": _match(entry.get("match")),
                "note": _text(entry.get("note"), 200),
            }
        )
    return out


def _source(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    authors = raw.get("authors")
    return {
        "title": _text(raw.get("title")),
        "authors": [a for a in (_text(x, 200) for x in authors) if a][:50]
        if isinstance(authors, list)
        else [],
        "year": _int(raw.get("year")),
        "journal": _text(raw.get("journal"), 300),
    }


def _item(raw) -> dict | None:
    if not isinstance(raw, dict) or raw.get("claim_type") != "citation":
        return None
    key = _text(raw.get("cite_key") or raw.get("claim_id"), 200)
    status = raw.get("status")
    if not key or status not in CITATION_STATES:
        return None
    link = raw.get("link")
    sha = raw.get("bib_entry_sha256")
    check = raw.get("check") if isinstance(raw.get("check"), dict) else {}
    return {
        "cite_key": key,
        "claim_type": "citation",
        "status": status,
        "outcome": _text(raw.get("outcome"), 40),
        "checked": raw.get("checked") is True,
        "reason": _text(raw.get("reason")),
        "reference": _text(raw.get("reference"), 1_000),
        "doi": _text(raw.get("doi"), 300),
        "link": link if isinstance(link, str) and _HTTPS.match(link) else None,
        "file_path": _text(raw.get("file_path"), 500),
        "line_number": _int(raw.get("line_number")),
        "bib_file": _text(raw.get("bib_file"), 500),
        "bib_entry_sha256": sha if isinstance(sha, str) and _HEX64.match(sha) else None,
        "resolver": _text(check.get("resolver"), 120),
        "checked_at": _text(check.get("checked_at"), 40),
        "fields": _fields(check.get("fields")),
        "source": _source(check.get("source")),
    }


def _meanings(raw) -> dict:
    legend = raw.get("legend") if isinstance(raw.get("legend"), dict) else {}
    block = legend.get("citations") if isinstance(legend.get("citations"), dict) else {}
    out = {}
    for entry in block.get("statuses") or []:
        if isinstance(entry, dict) and entry.get("status") in CITATION_STATES:
            meaning = _text(entry.get("meaning"), 200)
            if meaning:
                out[entry["status"]] = meaning
    return out


def read_citation_claims(bundle) -> dict:
    """``{"items", "counts", "summary", "meanings"}`` from the bundle's claims.json.

    ``items``: one sanitised entry per citation claim (see module docstring).
    ``counts``: ``{total, verified, suspect, failed, checked}``, computed here
    from the items so they always agree with what is listed. ``summary``: the
    registry's one-line summary when it wrote one. ``meanings``: what each
    citation state means, in the registry's words.
    """
    empty = {"items": [], "counts": _counts([]), "summary": None, "meanings": {}}
    try:
        with ResourceReader(bundle.root) as reader:
            raw = json.loads(reader.read("claims.json", limit=_LIMIT))
    except (ResourceError, OSError, ValueError):
        return empty
    if not isinstance(raw, dict) or not isinstance(raw.get("citations"), list):
        return empty
    items = [item for item in map(_item, raw["citations"]) if item]
    attestation = (
        raw.get("attestation") if isinstance(raw.get("attestation"), dict) else {}
    )
    counts = attestation.get("citation_counts")
    summary = _text(counts.get("text"), 200) if isinstance(counts, dict) else None
    return {
        "items": items,
        "counts": _counts(items),
        "summary": summary,
        "meanings": _meanings(raw),
    }


def _counts(items: list[dict]) -> dict:
    out = {"total": len(items), "checked": sum(1 for i in items if i["checked"])}
    for state in CITATION_STATES:
        out[state] = sum(1 for i in items if i["status"] == state)
    return out
