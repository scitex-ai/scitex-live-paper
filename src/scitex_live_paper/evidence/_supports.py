"""The claims a claim rests on, read from its evidence graph (contract 1.6.0).

A claim that rests on others (a conclusion sentence, say) has, in its graph,
one ``claim`` node per upstream claim or citation (label: the claim id, or
``cite:<key>``) and a file node (``input``, ``output``) per file, each with
its own ``state``, joined to the claim by ``supports`` edges (supporter ->
supported). The reader draws a line from the sentence to each claim it names
directly; supports of supports stay in the graph page.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

__all__ = ["claim_supports", "direct_supports"]

SUPPORTS = "supports"


def _root(graph: Mapping[str, Any], nodes: Mapping[str, Mapping]) -> str | None:
    """The claim's own node: ``c`` (the usual id), else the one supports target
    that supports nothing itself."""
    if "c" in nodes:
        return "c"
    edges = [e for e in graph.get("edges") or [] if e.get("kind") == SUPPORTS]
    sources = {e.get("source") for e in edges}
    roots = {e.get("target") for e in edges} - sources
    return roots.pop() if len(roots) == 1 else None


def _kind(node: Mapping[str, Any], label: str) -> str:
    if node.get("kind") != "claim":
        return "file"
    return "citation" if label.startswith("cite:") else "claim"


def direct_supports(graph: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """``[{"id", "kind", "state"}]`` for each node a ``supports`` edge joins to
    the claim's own node, in edge order, each once. ``kind`` is ``claim``,
    ``citation`` or ``file``; ``state`` is the node's own (``None`` if absent)."""
    if not graph:
        return []
    nodes = {n.get("id"): n for n in graph.get("nodes") or [] if isinstance(n, Mapping)}
    root = _root(graph, nodes)
    out, seen = [], set()
    for edge in graph.get("edges") or []:
        if edge.get("kind") != SUPPORTS or edge.get("target") != root:
            continue
        node = nodes.get(edge.get("source"))
        label = node and node.get("label")
        if not isinstance(label, str) or not label or label in seen:
            continue
        seen.add(label)
        out.append(
            {"id": label, "kind": _kind(node, label), "state": node.get("state")}
        )
    return out


def claim_supports(
    claims: Iterable[Mapping[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """``{claim_id: direct_supports}`` for every claim that rests on others.

    A number read from its own source file rests on no other claim: the
    evidence pane names that file, and there is no line to draw.
    """
    out = {}
    for claim in claims:
        supports = direct_supports(claim.get("graph"))
        if any(support["kind"] != "file" for support in supports):
            out[claim["claim_id"]] = supports
    return out
