"""The review packet: the ONE payload every view is rendered from.

Built from a validated evidence report. The human view (needs-inspection
list, highlighted paper, per-claim graph pages) and the machine adapter
(``export-review`` CLI, MCP tools) all read this dict, so they cannot
disagree. Only registered claims appear; nothing is said about other text.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from ._contract import validate_report
from ._states import (
    DECLARED,
    FAILURE_SYMBOL,
    LABELS,
    PACKET_ORDER,
    SUPPORTED,
    SYMBOLS,
    failure_label,
)

__all__ = [
    "PACKET_SCHEMA",
    "PACKET_SCHEMA_VERSION",
    "SCOPE",
    "build_review_packet",
    "failing_nodes",
    "find_claim",
    "iter_entries",
    "place_text",
    "review_text",
    "self_proof_line",
    "verification_block",
]

PACKET_SCHEMA = "scitex-live-paper.review-packet"
#: 1.1.0 adds ``failing_nodes`` per entry (from report node ``failure``).
#: 1.2.0 adds ``source.value`` + ``source.value_reported`` (report 1.2.0).
#: 1.3.0 adds top-level ``self_proof`` (the bundle's reproduction receipt or null).
#: 1.4.0 adds top-level ``project_name`` and ``external`` on each entry's
#: ``location`` / ``source`` (report 1.3.0); ``project_root`` is null when the
#: report omits it, as 1.3.0 providers do.
#: 1.5.0 adds the optional ``verification`` per entry (the provider's verdict
#: verified / unverifiable / contradicted and the level it reached).
#: 1.6.0 adds the state ``declared_exception`` with its own list ``declared``: supported
#: by the report, but a step behind it was declared by hand and not re-run (report 1.7.0).
PACKET_SCHEMA_VERSION = "1.6.0"

SCOPE = (
    "Registered claims only. Text that is not a registered claim is not "
    "assessed: it may or may not be supported; no graph connects it."
)


def _position(entry: Mapping[str, Any]) -> tuple:
    loc = entry.get("location") or {}
    return (str(loc.get("file") or ""), loc.get("line") or 0, entry["claim_id"])


def failing_nodes(graph: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """The nodes of *graph* the provider marked as where the evidence broke.

    In graph order; each carries the node's id/kind/label plus the failure
    kind, its plain-language label, and the provider's one-line detail.
    """
    out: list[dict[str, Any]] = []
    for n in (graph or {}).get("nodes") or []:
        failure = n.get("failure")
        if not failure:
            continue
        out.append(
            {
                "id": n["id"],
                "kind": n["kind"],
                "label": n["label"],
                "failure": failure["kind"],
                "failure_label": failure_label(failure["kind"]),
                "detail": failure.get("detail"),
            }
        )
    return out


def _entry(claim: Mapping[str, Any], graph_urls: Mapping[str, str]) -> dict[str, Any]:
    declared = claim.get("declared_exception")
    state = DECLARED if declared and claim["state"] == SUPPORTED else claim["state"]
    label = LABELS[state]
    if state == SUPPORTED and claim.get("guest_withheld") is True:
        label = "Checked, part of it private"
    loc = claim.get("location") or {}
    src = claim.get("source") or {}
    entry = {
        "claim_id": claim["claim_id"],
        "location": {
            "file": loc.get("file"),
            "line": loc.get("line"),
            "label": loc.get("label"),
            "external": loc.get("external"),
        },
        "claim_type": claim.get("claim_type"),
        "stated_text": claim.get("stated_text"),
        "stated_value": claim.get("stated_value"),
        "state": state,
        "label": label,
        "symbol": SYMBOLS[state],
        # The declared step is what a reader must hear, in the author's words.
        "reason": declared["reason"] if state == DECLARED else claim["reason"],
        "needs_inspection": state not in (SUPPORTED, DECLARED),
        "source": {
            "file": src.get("file"),
            "external": src.get("external"),
            "locator": src.get("locator"),
            # A source value of null is a value; only an absent key means
            # the provider did not read one.
            "value": src.get("value"),
            "value_reported": "value" in src,
        },
        "details": list(claim.get("details") or []),
        "provider_status": claim.get("provider_status"),
        "graph": claim.get("graph"),
        "failing_nodes": failing_nodes(claim.get("graph")),
        "graph_error": claim.get("graph_error"),
        "graph_url": graph_urls.get(claim["claim_id"]),
    }
    if declared:
        entry["declared_exception"] = {
            "reason": declared["reason"],
            "steps": list(declared.get("steps") or []),
        }
    if isinstance(claim.get("evidence_relation"), str):
        entry["evidence_relation"] = claim["evidence_relation"]
    verification = verification_block(claim.get("verification"))
    if verification is not None:
        entry["verification"] = verification
    return entry


#: The provider's honest verdicts (its verification levels):
#: ``unverifiable`` says the link cannot be proven -- never that the result is
#: wrong, and never a pass.
VERDICTS = ("verified", "unverifiable", "contradicted")


def _text_pair(value: Any) -> dict[str, str] | None:
    if isinstance(value, str) and value:
        return {"en": value}
    if not isinstance(value, Mapping):
        return None
    pair = {k: v for k, v in value.items() if k in ("en", "ja") and isinstance(v, str) and v}
    return pair or None


def verification_block(raw: Any) -> dict[str, Any] | None:
    """A claim's ``verification`` (verdict, achieved level 0-4, reason, label, time), or None.

    Read from the report claim as the provider wrote it (``verdict``, or
    ``status`` from providers that named it so); anything malformed is left
    out, and the reader then falls back to the contract ``state``.
    """
    if not isinstance(raw, Mapping):
        return None
    verdict = raw.get("verdict", raw.get("status"))
    if verdict not in VERDICTS:
        return None
    level = raw.get("achieved_level")
    level = level if isinstance(level, int) and not isinstance(level, bool) and 0 <= level <= 4 else 0
    if verdict == "unverifiable":
        level = 0  # nothing was proven
    block: dict[str, Any] = {"verdict": verdict, "achieved_level": level}
    for key in ("reason", "label"):
        pair = _text_pair(raw.get(key))
        if pair:
            block[key] = pair
    for key in ("checked_at", "verified_at", "time"):
        if isinstance(raw.get(key), str) and raw[key]:
            block["checked_at"] = raw[key]
            break
    return block


def build_review_packet(
    report: Mapping[str, Any],
    graph_urls: Mapping[str, str] | None = None,
    *,
    self_proof: Any = None,
) -> dict[str, Any]:
    """Order *report*'s claims for review: needs inspection, declared by hand, supported.

    *self_proof* is the bundle's optional reproduction receipt
    (:class:`scitex_live_paper.bundle.SelfProof`); the packet carries its
    ``to_dict()`` form under ``self_proof``, or ``None`` when there is none.
    """
    validate_report(report)
    urls = graph_urls or {}
    rank = {s: i for i, s in enumerate(PACKET_ORDER)}
    entries = [_entry(c, urls) for c in report["claims"]]
    needs = sorted(
        (e for e in entries if e["needs_inspection"]),
        key=lambda e: (rank[e["state"]], *_position(e)),
    )
    declared = sorted((e for e in entries if e["state"] == DECLARED), key=_position)
    supported = sorted((e for e in entries if e["state"] == SUPPORTED), key=_position)
    counts = {s: 0 for s in PACKET_ORDER}
    for e in entries:
        counts[e["state"]] += 1
    return {
        "schema": PACKET_SCHEMA,
        "schema_version": PACKET_SCHEMA_VERSION,
        "scope": SCOPE,
        "provider": dict(report["provider"]),
        "evidence_report_version": report["schema_version"],
        "project_root": report.get("project_root"),
        "project_name": report.get("project_name"),
        "states": {s: LABELS[s] for s in PACKET_ORDER},
        "symbols": {s: SYMBOLS[s] for s in PACKET_ORDER},
        "counts": counts,
        "needs_inspection": needs,
        "declared": declared,
        "supported": supported,
        "self_proof": self_proof.to_dict() if self_proof is not None else None,
    }


def self_proof_line(receipt: Mapping[str, Any] | None) -> str | None:
    """The one reader line for a packet's ``self_proof`` (``None`` when absent).

    The PDF reader (viewer.js) words the line identically.
    """
    if not receipt:
        return None
    if receipt["verdict"] == "FAIL":
        failures = receipt.get("failures") or []
        first = failures[0] if failures else "no failure detail recorded"
        return f"self-proof FAILED on {receipt['date']}: {first}"
    claims = receipt["claims"]
    return (
        f"self-proof: {claims['ok']}/{claims['committed']} claims re-derived "
        f"from a fresh checkout on {receipt['date']}"
    )


def iter_entries(packet: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    """Every claim entry of a packet: needs inspection, declared by hand, supported."""
    yield from packet["needs_inspection"]
    yield from packet.get("declared") or ()  # none before 1.6.0
    yield from packet["supported"]


def find_claim(packet: Mapping[str, Any], claim_id: str) -> Mapping[str, Any] | None:
    """One claim's packet entry (state, reason, source, graph), or ``None``."""
    return next((e for e in iter_entries(packet) if e["claim_id"] == claim_id), None)


def without_drawings(packet: Mapping[str, Any]) -> dict[str, Any]:
    """A copy of *packet* whose claim graphs carry no pre-drawn ``rendering``.

    A drawing is a view of a graph, a few hundred kB of SVG per claim; the
    packet as a whole is read for its states and graphs, and each claim's
    drawing is served on its own (``claim.json``, the graph page).
    """

    def slim(entry):
        graph = entry.get("graph")
        if not isinstance(graph, Mapping) or "rendering" not in graph:
            return entry
        return {**entry, "graph": {k: v for k, v in graph.items() if k != "rendering"}}

    lists = ("needs_inspection", "declared", "supported")
    return {
        **packet,
        **{name: [slim(e) for e in packet[name]] for name in lists if name in packet},
    }


def _text_node_name(node: Mapping[str, Any]) -> str:
    name = f"{node['kind']}:{node['label']}"
    failure = node.get("failure")
    if failure:
        name += f" [{FAILURE_SYMBOL} {failure_label(failure['kind']).upper()}]"
    return name


#: Keys that only wrap a claim's one place in its source.
_ONE_PLACE = {"value", "."}


def place_text(locator: Any) -> str | None:
    """Where in the source file a value stands, in plain words; None for no place.

    ``{"value": {"pointer": "/n_rows"}}`` reads "/n_rows", ``{"row": 2, "column":
    "gdp"}`` "row 2, column gdp", and several places "n: /n; N: /total".
    """
    if locator is None or locator == {}:
        return None
    if not isinstance(locator, Mapping):
        return str(locator)
    if any(isinstance(place, Mapping) for place in locator.values()):
        if len(locator) == 1 and set(locator) <= _ONE_PLACE:
            return place_text(next(iter(locator.values())))
        return "; ".join(f"{name}: {place_text(place)}" for name, place in locator.items())
    if set(locator) in ({"pointer"}, {"value"}):
        return str(next(iter(locator.values())))
    return ", ".join(f"{name} {place}" for name, place in locator.items())


def _review_lines(e: Mapping[str, Any]) -> list[str]:
    """One claim's verdict, source and values, as a person reads them."""
    from .._renderer._figure_claims import figure_texts
    from .._renderer._values import display_value

    loc, src = e["location"], e["source"]
    status = e["provider_status"] or {}
    raw = f" (the provider's own verdict: {status.get('name')})" if status.get("name") else ""
    where = f"{loc['file']}, line {loc['line']}" if loc["line"] else loc["file"]
    # A figure claim states TeX (\ref{fig:...}): it reads as the figure's name.
    figure = figure_texts([e]).get(e["claim_id"])
    stated = figure["name"] if figure else display_value(e["stated_value"], e["stated_text"])
    said = figure["name"] if figure else e["stated_text"]
    lines = [
        f"- {e['symbol']} {e['label']}: {e['claim_id']}"
        + (f" @ {where}" if where else "")
        + (f' "{said}"' if said else "")
        + f" -- {e['reason']}{raw}"
    ]
    steps = (e.get("declared_exception") or {}).get("steps")
    if steps:
        lines.append(f"    declared steps: {', '.join(steps)}")
    if src["file"]:
        place = place_text(src["locator"])
        lines.append(f"    source: {src['file']}" + (f", at {place}" if place else ""))
    else:
        lines.append("    source: none linked")
    if src.get("value_reported"):
        lines.append(
            f"    stated value: {stated or 'not stated'}"
            f"  source value: {display_value(src['value']) or 'none'}"
        )
    return lines


def review_text(packet: Mapping[str, Any]) -> str:
    """Plain-text rendering of a review packet (graphs as edge lists)."""
    counts = ", ".join(
        f"{packet['states'][k]}: {v}" for k, v in packet["counts"].items()
    )
    prov = packet["provider"]
    out = [
        f"Registered-claim evidence review — provider {prov.get('name')} {prov.get('version') or ''}".rstrip(),
        f"schema {packet['schema']} v{packet['schema_version']}",
        packet["scope"],
        f"Counts: {counts}",
    ]
    receipt = self_proof_line(packet.get("self_proof"))
    if receipt:
        out.append(receipt)
    out.append("")
    for title, key in (
        ("NEEDS INSPECTION", "needs_inspection"),
        ("DECLARED BY HAND, NOT RE-RUN", "declared"),
        ("SUPPORTED", "supported"),
    ):
        entries = packet.get(key) or []
        out.append(f"== {title} ({len(entries)}) ==")
        for e in entries:
            out += _review_lines(e)
            for f in e.get("failing_nodes") or []:
                detail = f" -- {f['detail']}" if f.get("detail") else ""
                out.append(
                    f"    evidence broke at: {FAILURE_SYMBOL} {f['failure_label'].upper()} "
                    f"{f['kind']}:{f['label']}{detail}"
                )
            graph = e["graph"]
            if graph is None:
                out.append(
                    f"    claim graph: none ({e['graph_error'] or 'not supplied'})"
                )
                continue
            names = {n["id"]: _text_node_name(n) for n in graph["nodes"]}
            for edge in graph["edges"]:
                out.append(f"    {names[edge['source']]} -> {names[edge['target']]}")
        out.append("")
    return "\n".join(out)
