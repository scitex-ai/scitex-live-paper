"""Claim marks in manuscript text: where each registered claim is shown.

Moved out of ``paper.py`` (the page renderer) so that the rules for placing
a claim's mark in its TeX line stay in one module: value macros
(``\\vclaim`` / ``\\clewval``, also with TeX-escaped ids), stale recorded
lines, repeated uses, and brace-wrapping macros (``_sentence_claims``).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from markupsafe import Markup, escape

from ._latex_inline import _syntax
from ._sentence_claims import plain_id, sentence_wrappers
from ._values import display_value

__all__ = ["highlight_lines", "mark"]


def _mark(entry: Mapping[str, Any], inner: str, *, anchor: bool = True) -> str:
    """A claim's mark; *anchor* False omits ``id`` (a repeated use of a claim,
    so ``#claim-<id>`` stays unique and points at its first use)."""
    title = f"{entry['label']}: {entry['reason']}"
    href = entry.get("graph_url") or "#"
    ident = f'id="claim-{escape(entry["claim_id"])}" ' if anchor else ""
    return (
        f'<mark class="lp-claim-span" {ident}'
        f'data-claim-id="{escape(entry["claim_id"])}" data-support="{escape(entry["state"])}" '
        f'title="{escape(title)}"><a href="{escape(href)}" aria-haspopup="dialog" '
        f'aria-controls="lp-claim-panel">{inner}'
        f'<sup aria-label="{escape(entry["label"])}">{escape(entry["symbol"])}</sup></a></mark>'
    )


def _value_macro(claim_id: str) -> re.Pattern[str]:
    """``\\vclaim{id}``, ``\\vclaim[fmt]{id}`` or its alias ``\\clewval{id}``."""
    # TeX source writes an id's underscores as ``\\_`` (served\\_ready).
    written = re.escape(claim_id).replace("_", r"\\?_")
    return re.compile(
        r"\\(?:vclaim(?:\[[^\]]*\])?|clewval)\s*\{\s*" + written + r"\s*\}"
    )


def _macro_line(lines: list[str], entry: Mapping[str, Any]) -> int | None:
    """The line to mark *entry* on: its recorded line, unless that line lost it.

    A report records the line of a claim when the evidence was built; text
    edited since (a line added above) shifts the claim's ``\\vclaim{id}``
    while the report keeps the old number, so the claim used to fall back to
    a whole-line mark at the start of an unrelated line with its macro shown
    raw. When the recorded line has no ``\\vclaim{id}`` of this claim but
    exactly ONE line of the file has, that line is used. The provider's
    verdict is never changed; only where the mark sits.
    """
    line = entry["location"].get("line")
    macro = _value_macro(entry["claim_id"])
    if (
        isinstance(line, int)
        and 1 <= line <= len(lines)
        and macro.search(lines[line - 1])
    ):
        return line
    hits = [n for n, raw in enumerate(lines, start=1) if macro.search(raw)]
    return hits[0] if len(hits) == 1 else line


#: any value macro: ``\\vclaim{id}``, ``\\vclaim[fmt]{id}``, ``\\clewval{id}``
_ANY_VALUE = re.compile(
    r"\\(?:vclaim(?:\[[^\]]*\])?|clewval)\s*\{\s*((?:[^{}\\]|\\_)+?)\s*\}"
)


def highlight_lines(
    text: str,
    entries: list[Mapping[str, Any]],
    *,
    registered: Mapping[str, Mapping[str, Any]] | None = None,
    anchored: set[str] | None = None,
) -> list[Markup]:
    """Escape *text* line by line, marking each registered claim's span.

    Registered ``\\vclaim{id}`` macros display their stated value. This
    never substitutes a source value or changes the provider's verdict.
    Untagged text is returned escaped and unmarked.

    A value macro of a claim in *registered* (``{claim_id: entry}``, every
    claim of the paper) is marked wherever it is used, also on a line or in
    a file other than the one the claim is located at. *anchored* collects
    the claims already given their ``#claim-<id>`` anchor (shared across the
    files of a paper), so a repeated use gets a mark without one.

    A ``\\sclaim{id}{supports}{sentence}`` shows only its sentence: the
    opening and the closing brace become source-only syntax
    (:mod:`._sentence_claims`), and a registered sentence claim is marked at
    the opening, so the claims inside the sentence keep their own marks.
    """
    lines = text.splitlines()
    by_line: dict[int, list[Mapping[str, Any]]] = {}
    for e in entries:
        line = _macro_line(lines, e)
        if isinstance(line, int):
            by_line.setdefault(line, []).append(e)
    wrappers = sentence_wrappers(text)
    by_id = {e["claim_id"]: e for e in entries}
    macro_owner = dict(registered or {})
    macro_owner.update(by_id)
    anchored = anchored if anchored is not None else set()
    sentence_ids = {
        w.claim_id
        for pieces in wrappers.values()
        for w in pieces
        if w.claim_id in by_id
    }

    out: list[Markup] = []
    for n, raw in enumerate(lines, start=1):
        claims = [e for e in by_line.get(n, []) if e["claim_id"] not in sentence_ids]
        here = {e["claim_id"] for e in claims}
        for used in _ANY_VALUE.finditer(raw):
            cid = plain_id(used.group(1))
            owner = macro_owner.get(cid)
            if owner is not None and cid not in here and cid not in sentence_ids:
                claims.append(owner)
                here.add(cid)
        wraps = wrappers.get(n, [])
        if not claims and not wraps:
            out.append(Markup(escape(raw)))
            continue
        #: (start, end, entry or None, html shown for raw[start:end])
        pieces: list[tuple[int, int, Mapping[str, Any] | None, str]] = [
            (
                w.start,
                w.end,
                by_id.get(w.claim_id or ""),
                _syntax(str(escape(raw[w.start : w.end])))
                + (
                    f'<span class="lp-tex-rendered">{w.shown}</span>' if w.shown else ""
                ),
            )
            for w in wraps
        ]
        whole: list[Mapping[str, Any]] = []
        for e in claims:
            stated = e.get("stated_text") or ""
            at = raw.find(stated) if stated else -1
            end, display = at + len(stated), stated
            macro = _value_macro(e["claim_id"]).search(raw)
            value = display_value(e.get("stated_value"), e.get("stated_text"))
            if macro is not None and value is not None:
                at, end = macro.span()
                display = value
            taken = any(a < end and at < b for a, b, _, _ in pieces)
            if at >= 0 and not taken:
                pieces.append((at, end, e, str(escape(display))))
            else:
                whole.append(e)
        pieces.sort(key=lambda p: p[0])
        html, pos = [], 0
        for a, b, e, shown in pieces:
            html.append(str(escape(raw[pos:a])))
            if e is None:
                html.append(shown)
            else:
                html.append(_mark(e, shown, anchor=e["claim_id"] not in anchored))
                anchored.add(e["claim_id"])
            pos = b
        html.append(str(escape(raw[pos:])))
        line_html = "".join(html)
        for e in whole:
            line_html = _mark(e, line_html, anchor=e["claim_id"] not in anchored)
            anchored.add(e["claim_id"])
        out.append(Markup(line_html))
    return out


mark = _mark


# EOF
