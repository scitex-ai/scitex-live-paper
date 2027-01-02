"""Project evidence for guests without carrying metadata about withheld files."""

import re
from collections import defaultdict
from collections.abc import Mapping

from ..evidence._contract import inline_graph_refs
from ..evidence._present import node_file_ref
from ..evidence._states import NOT_CHECKABLE, STATES

WITHHELD = "Not open to guests"
_WITHHELD_REASON = "Some evidence steps are not open to guests."
_DIGEST = re.compile(r"(?:sha256:)?(?:[0-9a-fA-F]{32}|[0-9a-fA-F]{64})")
_NUMERIC = re.compile(r"[+\-−]?[0-9][0-9., +\-−eE/%]*")


def mapping(value):
    return value if isinstance(value, Mapping) else {}


def graph_parts(report, row):
    graph = mapping(row.get("graph"))
    ref = graph.get("ref")
    base = (
        mapping(mapping(report.get("graphs")).get(ref)) if isinstance(ref, str) else {}
    )
    return base, graph


def node_files(node):
    ref = node_file_ref(node)
    script = mapping(node.get("script")).get("file")
    return ref.path if ref is not None else None, script


def _withheld_ids(parts, allows):
    return {
        node.get("id")
        for part in parts
        for node in part.get("nodes") or ()
        if isinstance(node, Mapping)
        and isinstance(node.get("id"), str)
        and (
            node.get("external") is True
            or any(name is not None and not allows(name) for name in node_files(node))
        )
    }


def _effective_graph(parts):
    base, graph = parts
    if "ref" not in graph:
        return graph
    # Resolve only the shared graph that this claim uses.
    key = graph["ref"]
    if not isinstance(key, str) or not base:
        return {}
    try:
        payload = {"graphs": {key: base}, "claims": [{"graph": graph}]}
        return inline_graph_refs(payload)["claims"][0]["graph"]
    except (KeyError, TypeError, ValueError):
        return {}


def _numeric(value):
    if (
        type(value) in {int, float}
        or isinstance(value, str)
        and _NUMERIC.fullmatch(value)
    ):
        return value
    return None


def _digest(value):
    return value if isinstance(value, str) and _DIGEST.fullmatch(value) else None


def _upstream(starts, links, *, stop=()):
    incoming = defaultdict(set)
    for source, target, _ in links:
        incoming[target].add(source)
    visited = set(stop)
    pending = set(starts) - visited
    while pending:
        node = pending.pop()
        visited.add(node)
        pending.update(incoming[node] - visited)
    return visited - set(stop)


def _safe_graph(graph, withheld, claim_id, source, allows, claim_ids):
    nodes, edges = graph.get("nodes"), graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return None
    by_id = {
        node["id"]: node
        for node in nodes
        if isinstance(node, Mapping) and isinstance(node.get("id"), str)
    }
    if len(by_id) != len(nodes):
        return None
    output_ids = {
        key
        for key, node in by_id.items()
        if key not in withheld
        and node.get("kind") == "output"
        and node.get("label") == source
        and _digest(node.get("hash"))
    }
    # A private branch can be withheld only when the graph explicitly
    # connects the authorized result to this claim.
    claim_nodes = {
        key
        for key, node in by_id.items()
        if key not in withheld
        and node.get("kind") == "claim"
        and (key == "c" or node.get("label") == claim_id)
    }
    links = [
        (edge["source"], edge["target"], edge.get("kind"))
        for edge in edges
        if isinstance(edge, Mapping)
        and all(
            isinstance(edge.get(key), str) and edge[key] in by_id
            for key in ("source", "target")
        )
    ]
    if len(links) != len(edges):
        return None
    if not claim_nodes:
        outgoing = {source for source, _, _ in links}
        terminal_claims = {
            key
            for key, node in by_id.items()
            if key not in outgoing
            and key not in withheld
            and node.get("kind") == "claim"
        }
        if len(terminal_claims) == 1:
            claim_nodes = terminal_claims
    if withheld:
        # The result must reach the claim through open steps. It must also
        # separate every withheld dependency from the claim.
        public_results = output_ids & _upstream(claim_nodes, links, stop=withheld)
        if (
            not withheld <= _upstream(public_results, links)
            or withheld & _upstream(claim_nodes, links, stop=public_results)
        ):
            return None
    claim_ids = claim_ids | {claim_id}
    ids = {
        key: "c" if key == "c" and key not in withheld else f"step-{i}"
        for i, key in enumerate(by_id)
    }
    return {
        "nodes": [
            {
                "id": ids[key],
                **_safe_node(node, key in withheld, allows, claim_ids),
            }
            for key, node in by_id.items()
        ],
        "edges": [
            {
                "source": ids[a],
                "target": ids[b],
                **({"kind": "supports"} if kind == "supports" else {}),
            }
            for a, b, kind in links
        ],
    }


def _safe_node(node, withheld, allows, claim_ids):
    if withheld:
        return {"kind": "other", "label": WITHHELD}
    kind = node.get("kind")
    ref = node_file_ref(node)
    if kind in ("input", "output", "other") and ref and allows(ref.path):
        return {"kind": kind, "label": ref.path, "hash": _digest(ref.recorded)}
    if kind == "process":
        script = mapping(node.get("script"))
        name = script.get("file")
        result = {"kind": kind, "label": "Processing step"}
        if name and allows(name):
            result["script"] = {"file": name, "hash": _digest(script.get("hash"))}
        return result
    if kind == "claim":
        label = node.get("label")
        if isinstance(label, str) and label in claim_ids:
            return {"kind": kind, "label": label}
        return {
            "kind": kind,
            "label": node["id"] if node["id"] in claim_ids else "Registered claim",
        }
    return {"kind": "other", "label": "Evidence step"}


def guest_report(report, allows, limited_ids, claim_ids):
    """Project rows and record which claims are reduced or fail closed."""
    if not isinstance(report, Mapping) or not isinstance(report.get("claims"), list):
        return report, set(), set()
    rows = []
    limited = set()
    refused = set()
    for row in report["claims"]:
        if not isinstance(row, Mapping) or not isinstance(row.get("claim_id"), str):
            rows.append(row)
            continue
        claim_id = row["claim_id"]
        parts = graph_parts(report, row)
        withheld = _withheld_ids(parts, allows)
        source = mapping(row.get("source"))
        name = source.get("file")
        if not withheld and claim_id not in limited_ids:
            rows.append(row)
            continue
        update_source = mapping(row.get("update")).get("source")
        if (
            not allows(name)
            or source.get("external") is True
            or (update_source is not None and not allows(update_source))
        ):
            if withheld:
                refused.add(claim_id)
            rows.append(row)
            continue
        graph = _safe_graph(
            _effective_graph(parts), withheld, claim_id, name, allows, claim_ids
        )
        if graph is None and (withheld or row.get("graph") is not None):
            if withheld:
                refused.add(claim_id)
            rows.append(row)
            continue
        limited.add(claim_id)
        location = mapping(row.get("location"))
        state = row.get("state")
        if not isinstance(state, str) or state not in STATES:
            state = NOT_CHECKABLE
        # Keep the report verdict without exposing its free-text reasons or
        # declared step names.
        reason = _WITHHELD_REASON if withheld else "Recorded in the evidence report."
        declared = {}
        if row.get("declared_exception"):
            declaration = "A step was declared by hand and not re-run."
            if withheld:
                declaration = f"{declaration} {_WITHHELD_REASON}"
            declared = {"declared_exception": {"reason": declaration}}
        rows.append(
            {
                "claim_id": claim_id,
                "claim_type": row.get("claim_type"),
                "location": {
                    key: location[key] for key in ("file", "line") if key in location
                },
                "source": {
                    "file": name,
                    **(
                        {"value": value}
                        if (value := _numeric(source.get("value"))) is not None
                        else {}
                    ),
                },
                "stated_value": _numeric(row.get("stated_value")),
                "state": state,
                "reason": reason,
                **({"guest_withheld": True} if withheld else {}),
                **declared,
                "graph": graph,
            }
        )
    return {**report, "claims": rows}, limited, refused
