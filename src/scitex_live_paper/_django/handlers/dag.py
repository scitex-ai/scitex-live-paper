"""``api/dag`` — a claim's evidence graph drawing, or the bundle DAG source.

With ``claim_id``: the claim's drawing (contract 1.4.0), resolved by
:func:`scitex_live_paper.evidence.claim_drawing` — the provider's pre-drawn
``graph.rendering``, else an installed ``graph-render`` adapter, else
``drawing: null`` (the pane lists the sources instead). live-paper draws no
claim graph itself.

Without it: the bundle's ``dag.mmd`` string verbatim (the bundle-wide
navigator, still mermaid). Missing ``dag.mmd`` → JSON 404 so the pane hides
itself instead of rendering an empty graph.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

try:
    from django.http import JsonResponse
except ImportError as exc:
    raise ImportError(
        "scitex-live-paper's Django surface requires Django — "
        "install with: pip install 'scitex-live-paper[all]'"
    ) from exc

from scitex_live_paper.bundle import _anchored_claim_ids
from scitex_live_paper.evidence import claim_drawing, find_claim
from scitex_live_paper.evidence._present import file_key

from .._evidence_files import ResourceError
from .._evidence_request import request_evidence
from ..services import get_request_bundle_state

__all__ = ["handle_dag"]


def handle_dag(request) -> JsonResponse:
    """Serve the selected claim's evidence, or the legacy bundle graph."""
    claim_id = request.GET.get("claim_id")
    if claim_id:
        try:
            _, packet = request_evidence(request)
        except ResourceError as error:
            if error.status != 404:
                return JsonResponse(error.payload(), status=error.status)
        else:
            entry = find_claim(packet, claim_id)
            graph = entry and entry.get("graph")
            if graph is None:
                return JsonResponse(
                    {"error": "No evidence graph for this claim."}, status=404
                )
            references = [
                {
                    "id": f"n{index}",
                    "index": index,
                    "node_id": node["id"],
                    "label": node["label"],
                    "kind": node["kind"],
                    "script_file": (
                        node["script"].get("file")
                        if isinstance(node.get("script"), Mapping)
                        else None
                    ),
                }
                for index, node in enumerate(graph["nodes"])
                if node["kind"] in {"input", "output", "process"}
            ]
            kinds = {
                "claim": "claim",
                "process": "processing",
                "input": "input",
                "output": "output",
            }
            bundle = get_request_bundle_state(request).bundle
            anchored = claim_id in _anchored_claim_ids(
                bundle.claims, bundle.manuscript_path
            )
            return _graph_response(
                {
                    "drawing": claim_drawing(entry),
                    "navigation": {
                        node["id"]: {"kind": kinds[node["kind"]]}
                        for node in graph["nodes"]
                        if node["kind"] in kinds
                    },
                    "claim_id": claim_id if anchored else None,
                    "present": True,
                    "scope": "claim",
                    "provider": packet["provider"]["name"],
                    "state": entry["state"],
                    "reason": entry["reason"],
                    "references": references,
                    "chain": _chain(entry, graph),
                }
            )

    bundle = get_request_bundle_state(request).bundle
    mermaid = (bundle.dag or "").strip()
    if not mermaid:
        return JsonResponse({"error": "no dag.mmd in bundle"}, status=404)
    return _graph_response(
        {
            "mermaid": mermaid,
            "present": True,
            "scope": "bundle",
            "navigation": bundle.dag_navigation,
        }
    )


def _chain(entry: Mapping[str, Any], graph: Mapping[str, Any]) -> dict[str, Any]:
    """The claim's graph as text for the pane's evidence chain (evidence-chain.js).

    Every node as ``{"id", "index", "kind", "label", "state", "file", "failure",
    "failure_label", "detail"}`` (``state`` is a supporting claim's own, contract
    1.6.0; ``file`` is a run's script) and every edge as
    ``{"source", "target"}``; the pane reads the chain from the claim back
    through what each node rests on.
    """
    labels = {
        node.get("id"): node.get("failure_label")
        for node in entry.get("failing_nodes") or []
        if isinstance(node, Mapping)
    }
    nodes = []
    for index, node in enumerate(graph["nodes"]):
        script = node.get("script") if isinstance(node.get("script"), Mapping) else {}
        failure = (
            node.get("failure") if isinstance(node.get("failure"), Mapping) else None
        )
        nodes.append(
            {
                "id": node["id"],
                "index": index,
                "kind": node["kind"],
                "label": node.get("label"),
                "state": node.get("state"),
                "file": script.get("file"),
                # Where api/live-status keeps this file's present state.
                "file_key": file_key(node),
                "failure": failure.get("kind") if failure else None,
                "failure_label": labels.get(node["id"])
                or (failure.get("kind") if failure else None),
                "detail": failure.get("detail") if failure else None,
            }
        )
    edges = [
        {"source": edge["source"], "target": edge["target"]}
        for edge in graph.get("edges") or []
        if isinstance(edge, Mapping) and "source" in edge and "target" in edge
    ]
    return {"nodes": nodes, "edges": edges}


def _graph_response(payload: dict[str, Any]) -> JsonResponse:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    response = JsonResponse(
        {**payload, "graph_sha256": hashlib.sha256(encoded).hexdigest()}
    )
    response["Cache-Control"] = "private, no-store"
    return response
