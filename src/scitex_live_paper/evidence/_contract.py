"""The evidence-report contract: ids, versions, and a stdlib validator.

The authoritative shape is ``evidence-report.schema.json`` (shipped beside
this module); :func:`validate_report` enforces the same rules without a
JSON-Schema dependency, and the test suite checks the two agree.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ._states import STATES

__all__ = [
    "FAILURE_KIND_PATTERN",
    "GRAPH_ID_PATTERN",
    "GRAPH_NODE_KINDS",
    "REPORT_SCHEMA",
    "REPORT_SCHEMA_VERSION",
    "ContractError",
    "EvidenceError",
    "inline_graph_refs",
    "load_report",
    "schema_path",
    "validate_report",
]

REPORT_SCHEMA = "scitex-live-paper.evidence-report"
#: The contract version this release implements. Any ``1.x.y`` report is
#: accepted (minor bumps only add optional fields). 1.3.0 deprecates
#: ``project_root`` (providers omit it) and adds ``project_name`` plus
#: ``external`` on ``location`` / ``source``. 1.4.0 adds the optional
#: pre-drawn ``graph.rendering`` (see :mod:`._drawing`). 1.5.0 adds the
#: optional top-level ``graphs`` map: a claim's ``graph`` may name one by
#: ``ref`` and add its own nodes and edges (see :func:`inline_graph_refs`), so
#: provenance shared by many claims is written once. 1.6.0 adds a node's own
#: optional ``state``: a claim that rests on others carries one ``claim`` node
#: per upstream claim (``input`` per pinned file), each with its state, joined
#: by ``supports`` edges (see :mod:`._supports`). The optional top-level
#: ``checked_at`` is the moment the provider compared the files with their
#: record for this report: what a reader without the files is "as of".
#: 1.7.0 adds a claim's optional ``declared_exception`` ``{"reason", "steps"}``: a
#: step behind the value was declared by hand and not re-run.
REPORT_SCHEMA_VERSION = "1.7.0"
#: A ``graphs`` key (1.5.0).
GRAPH_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
GRAPH_NODE_KINDS = frozenset({"claim", "process", "input", "output", "other"})
#: A node's ``failure.kind`` (1.1.0) is a short lowercase token. Any token is
#: accepted so a later 1.x can name new kinds; unknown ones render verbatim.
FAILURE_KIND_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


class EvidenceError(Exception):
    """Base of every evidence-contract failure (bad report, missing provider)."""


class ContractError(EvidenceError, ValueError):
    """An evidence report does not conform to the contract."""


def schema_path() -> Path:
    """Path of the shipped JSON Schema for the evidence report."""
    return Path(__file__).resolve().parent / "evidence-report.schema.json"


def _fail(where: str, msg: str) -> None:
    raise ContractError(f"evidence report {where}: {msg}")


def _check_failure(failure: Any, where: str, node_id: Any) -> None:
    if failure is None:
        return
    if not isinstance(failure, Mapping):
        _fail(where, f"node {node_id!r}: failure must be an object or null")
    kind = failure.get("kind")
    if not isinstance(kind, str) or not FAILURE_KIND_PATTERN.match(kind):
        _fail(
            where,
            f"node {node_id!r}: failure.kind must be a short lowercase token, "
            f"got {kind!r}",
        )
    detail = failure.get("detail")
    if detail is not None and not isinstance(detail, str):
        _fail(where, f"node {node_id!r}: failure.detail must be a string or null")


def _check_graph(graph: Any, where: str) -> None:
    if not isinstance(graph, Mapping):
        _fail(where, "graph must be an object or null")
    nodes, edges = graph.get("nodes"), graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        _fail(where, "graph needs 'nodes' and 'edges' lists")
    ids = set()
    for n in nodes:
        if not isinstance(n, Mapping) or not all(
            k in n for k in ("id", "kind", "label")
        ):
            _fail(where, "each graph node needs id, kind, label")
        if n["kind"] not in GRAPH_NODE_KINDS:
            _fail(where, f"unknown node kind {n['kind']!r}")
        _check_failure(n.get("failure"), where, n["id"])
        # 1.6.0: a node's own state (a claim this one rests on, say).
        if n.get("state") is not None and n["state"] not in STATES:
            _fail(where, f"node {n['id']!r}: unknown state {n['state']!r}")
        ids.add(n["id"])
    for e in edges:
        if not isinstance(e, Mapping) or "source" not in e or "target" not in e:
            _fail(where, "each graph edge needs source and target")
        if e["source"] not in ids or e["target"] not in ids:
            _fail(
                where, f"edge {e['source']!r} -> {e['target']!r} names an unknown node"
            )


def _check_declared(declared: Any, where: str) -> None:
    if not isinstance(declared, Mapping):
        _fail(where, "declared_exception must be an object (leave it out when there is none)")
    if not isinstance(declared.get("reason"), str) or not declared["reason"].strip():
        _fail(where, "declared_exception.reason must be a non-empty string")
    steps = declared.get("steps", [])
    if not isinstance(steps, list) or not all(isinstance(s, str) and s for s in steps):
        _fail(where, "declared_exception.steps must be a list of names")


def _check_external(block: Mapping[str, Any], where: str, name: str) -> None:
    if "external" in block and not isinstance(block["external"], bool):
        _fail(where, f"{name}.external must be a boolean")


def _resolved(base: Mapping[str, Any], own: Mapping[str, Any], where: str) -> dict:
    """A claim's graph from a shared ``base`` and its ``own`` part (1.5.0 rule)."""
    own_nodes, own_edges = own.get("nodes", []), own.get("edges", [])
    if not isinstance(own_nodes, list) or not isinstance(own_edges, list):
        _fail(where, "a graph ref's own nodes and edges must be lists")
    by_id = {n["id"]: n for n in own_nodes if isinstance(n, Mapping) and "id" in n}
    base_ids = {n.get("id") for n in base["nodes"] if isinstance(n, Mapping)}
    nodes = [
        by_id.get(n.get("id"), n) if isinstance(n, Mapping) else n
        for n in base["nodes"]
    ]
    nodes += [
        n for n in own_nodes if not (isinstance(n, Mapping) and n.get("id") in base_ids)
    ]
    edges, seen = [], set()
    for edge in [*base["edges"], *own_edges]:
        key = json.dumps(edge, sort_keys=True, default=str)
        if key not in seen:
            seen.add(key)
            edges.append(edge)
    graph = {k: v for k, v in base.items() if k not in ("nodes", "edges")}
    graph.update({k: v for k, v in own.items() if k not in ("ref", "nodes", "edges")})
    graph.update(nodes=nodes, edges=edges)
    return graph


def inline_graph_refs(report: Any) -> Any:
    """Resolve a 1.5.0 report's graph references in place; return the report.

    ``graphs`` maps an id to a graph shared by several claims. A claim whose
    ``graph`` is ``{"ref": id, "nodes": [...], "edges": [...], ...}`` gets the
    shared graph's nodes, each replaced by the claim's own node of the same
    id, then the claim's other nodes; the shared edges then the claim's,
    exact duplicates dropped; and any other key from the claim over the
    shared graph's. ``graphs`` is removed. An unknown ref is a contract error.
    A 1.4 report (no ``graphs``, inline graphs) is returned unchanged.
    """
    if not isinstance(report, dict):
        return report
    graphs = report.pop("graphs", None)
    if graphs is not None and not isinstance(graphs, Mapping):
        _fail("", "graphs must be an object")
    for graph_id, graph in (graphs or {}).items():
        if not isinstance(graph_id, str) or not GRAPH_ID_PATTERN.match(graph_id):
            _fail("", f"graphs: invalid id {graph_id!r}")
        _check_graph(graph, f"graphs[{graph_id!r}]")
    for i, claim in enumerate(report.get("claims") or []):
        graph = claim.get("graph") if isinstance(claim, Mapping) else None
        if not isinstance(graph, Mapping) or "ref" not in graph:
            continue
        where = f"claims[{i}]"
        base = (
            (graphs or {}).get(graph["ref"]) if isinstance(graph["ref"], str) else None
        )
        if base is None:
            _fail(where, f"graph ref {graph['ref']!r} names no entry of graphs")
        claim["graph"] = _resolved(base, graph, where)
    return report


def validate_report(report: Any) -> Mapping[str, Any]:
    """Return *report* if it conforms to contract v1; raise :class:`ContractError`.

    A 1.5.0 report's graph references are resolved first, in place
    (:func:`inline_graph_refs`): every consumer then reads inline graphs.
    """
    report = inline_graph_refs(report)
    if not isinstance(report, Mapping):
        _fail("", "must be a JSON object")
    if report.get("schema") != REPORT_SCHEMA:
        _fail("", f"schema must be {REPORT_SCHEMA!r}, got {report.get('schema')!r}")
    version = str(report.get("schema_version", ""))
    if version.split(".")[0] != REPORT_SCHEMA_VERSION.split(".")[0]:
        _fail("", f"schema_version {version!r} is not a 1.x contract")
    provider = report.get("provider")
    if not isinstance(provider, Mapping) or not provider.get("name"):
        _fail("", "provider.name is required")
    for key in ("project_root", "project_name", "checked_at"):
        value = report.get(key)
        if value is not None and not isinstance(value, str):
            _fail("", f"{key} must be a string or null")
    claims = report.get("claims")
    if not isinstance(claims, list):
        _fail("", "claims must be a list")
    seen = set()
    for i, c in enumerate(claims):
        where = f"claims[{i}]"
        if not isinstance(c, Mapping):
            _fail(where, "must be an object")
        for key in ("claim_id", "location", "state", "reason"):
            if key not in c:
                _fail(where, f"missing required {key!r}")
        if c["claim_id"] in seen:
            _fail(where, f"duplicate claim_id {c['claim_id']!r}")
        seen.add(c["claim_id"])
        if c["state"] not in STATES:
            _fail(
                where,
                f"unknown state {c['state']!r} (expected one of {sorted(STATES)})",
            )
        if not isinstance(c["reason"], str) or not c["reason"]:
            _fail(where, "reason must be a non-empty string")
        if not isinstance(c["location"], Mapping):
            _fail(where, "location must be an object")
        _check_external(c["location"], where, "location")
        source = c.get("source")
        if isinstance(source, Mapping):
            _check_external(source, where, "source")
        line = c["location"].get("line")
        if line is not None and (not isinstance(line, int) or line < 1):
            _fail(where, "location.line must be a positive integer or null")
        if "declared_exception" in c:
            _check_declared(c["declared_exception"], where)
        if c.get("graph") is not None:
            _check_graph(c["graph"], where)
    return report


def load_report(path: str | Path) -> Mapping[str, Any]:
    """Read and validate an evidence-report JSON file a provider produced."""
    p = Path(path).expanduser()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot read evidence report {p}: {exc}") from exc
    return validate_report(data)
