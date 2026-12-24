"""A review packet with every claim's present state, for the pages people read.

The packet itself is the record: what the provider found when the paper was
made (``review.json`` serves it as such). The paper page, the graph page and
the text review show what holds NOW, from the same answer as the reader's
banner and marks (:mod:`._present`): a claim behind a changed file is no longer
"supported" there, and one whose files were not read is not green.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ._file_state import CHANGED
from ._packet import failing_nodes, iter_entries
from ._present import file_key
from ._states import (
    DECLARED,
    NO_EVIDENCE_GRAPH,
    NOT_CHECKABLE,
    NOT_SUPPORTED,
    PACKET_ORDER,
    SUPPORTED,
    SYMBOLS,
)
__all__ = ["bundle_day", "record_day", "with_present"]

#: present state -> (evidence state of the page, its label, its symbol). What was not
#: checked takes the state without a colour of its own: grey, no warning.
_SHOWN = {
    "changed": (NOT_SUPPORTED, "Changed since the record", SYMBOLS[NOT_SUPPORTED]),
    "mismatch": (NOT_SUPPORTED, "Not supported", SYMBOLS[NOT_SUPPORTED]),
    "rests_on_mismatch": (NOT_CHECKABLE, "Not confirmed", "?"),
    "checking": (NO_EVIDENCE_GRAPH, "Checking…", "…"),
    "as_recorded": (NO_EVIDENCE_GRAPH, "As of the record", "○"),
    "not_checked": (NO_EVIDENCE_GRAPH, "Not checked", "○"),
}
_UNKNOWN = {
    "state": "as_recorded",
    "say": {
        "en": "As of the record: the files behind it were not read again.",
        "ja": "記録したときの状態です。根拠のファイルは、いまは確認していません。",
    },
}


def record_day(packet: Mapping[str, Any]) -> str | None:
    """The day of the packet's newest check, ``YYYY-MM-DD``; None when it states none."""
    days = [
        str((e.get("verification") or {}).get("checked_at") or "")[:10]
        for e in iter_entries(packet)
    ]
    return max((day for day in days if len(day) == 10), default=None)


def bundle_day(bundle: Any, packet: Mapping[str, Any] | None) -> str | None:
    """The day a paper's record speaks of: the packet's, else the newest check in its claims."""
    days = [str(c.verified_at or "")[:10] for c in bundle.claims]
    return (record_day(packet) if packet else None) or max((day for day in days if len(day) == 10), default=None)


def _graph(graph: Any, files: Mapping[str, Mapping[str, Any]], state: str) -> Any:
    """The graph with the files that differ now marked, and the claim's own node with its *state*.

    Without its drawing, which shows the record.
    """
    if not isinstance(graph, Mapping):
        return graph
    nodes = []
    held = {edge.get("source") for edge in graph.get("edges") or []}
    for node in graph["nodes"]:
        now = files.get(file_key(node) or "", {}).get("state")
        if node["kind"] == "claim" and node["id"] not in held:
            nodes.append({**node, "present": state})
            continue
        nodes.append(
            {**node, "failure": {"kind": "changed", "detail": None}}
            if now == CHANGED
            else node
        )
    return {**{k: v for k, v in graph.items() if k != "rendering"}, "nodes": nodes}


def _entry(
    entry: Mapping[str, Any], present: Mapping[str, Any], files, language: str
) -> dict[str, Any]:
    shown = _SHOWN.get(present["state"])
    # Nothing to take back: what the record could not support is not supported now either.
    # A declared step stays declared, read again or not; only a finding against the value counts.
    kept = entry["state"] != SUPPORTED and present["state"] != "changed"
    if entry["state"] == DECLARED and present["state"] in ("mismatch", "rests_on_mismatch"):
        kept = False
    if shown is None or kept:
        return {**entry, "present": present["state"]}
    state, label, symbol = shown
    graph = _graph(entry.get("graph"), files, present["state"])
    out = {
        **{k: v for k, v in entry.items() if k != "verification"},
        "present": present["state"],
        "state": state,
        "label": label,
        "symbol": symbol,
        "reason": present["say"].get(language) or present["say"]["en"],
        "needs_inspection": True,
        "graph": graph,
        "failing_nodes": failing_nodes(graph),
    }
    return out


def with_present(
    packet: Mapping[str, Any], status: Mapping[str, Any] | None, language: str = "en"
) -> dict[str, Any]:
    """*packet* as it holds now, by *status* (``check_claims``); None: as of the record."""
    known = {c["claim_id"]: c["present"] for c in (status or {}).get("claims") or ()}
    files = (status or {}).get("files") or {}
    entries = [
        _entry(e, known.get(e["claim_id"], _UNKNOWN), files, language)
        for e in iter_entries(packet)
    ]
    rank = {state: i for i, state in enumerate(PACKET_ORDER)}
    needs = sorted(
        (e for e in entries if e["needs_inspection"]), key=lambda e: rank[e["state"]]
    )
    counts = {
        state: sum(e["state"] == state for e in entries) for state in PACKET_ORDER
    }
    return {
        **packet,
        "present": True,
        "counts": counts,
        "states": {**packet["states"], NO_EVIDENCE_GRAPH: "Not checked, or no evidence graph"},
        "needs_inspection": needs,
        "declared": [e for e in entries if e["state"] == DECLARED],
        "supported": [e for e in entries if e["state"] == SUPPORTED],
    }
