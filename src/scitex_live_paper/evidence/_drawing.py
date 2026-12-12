"""The display slot for a claim's evidence graph.

A claim's graph arrives either already drawn (``graph.rendering``, contract
1.4.0, written by the evidence provider into the bundle's
``evidence-report.json``) or, since contract 1.5.0 by default, as data only.
Then the reader draws it in the browser from the graph's nodes and edges
(``graph-layout.js``); :func:`claim_drawing` returns ``None`` and the page
passes the data on. A ``graph-render`` adapter (port of the
``scitex.livepaper.renderers`` entry-point group) still draws on request:
passed as *renderer*, or the installed one with ``on_demand=True``.

:func:`claim_drawing` returns what every surface displays: the SVG as an
image source (a ``data:`` URI, so a drawing can never run script or load
anything) plus one positioned control per node.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
from collections import OrderedDict
from collections.abc import Mapping
from typing import Any

import scitex_logging as slogging

from ..ports import discover
from ..ports.protocols import GRAPH_RENDER_PORT

__all__ = ["MAX_DRAWING_BYTES", "claim_drawing", "graph_renderer", "valid_rendering"]

log = slogging.getLogger(__name__)

#: A claim graph drawing larger than this is refused (and the node list shown).
MAX_DRAWING_BYTES = 4 * 1024 * 1024
_MEDIA_TYPE = "image/svg+xml"
_KIND_WORD = {"process": "Run", "input": "Input", "output": "Output", "claim": "Claim"}


def _number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def valid_rendering(rendering: Any) -> bool:
    """Whether *rendering* is a usable contract 1.4.0 ``graph.rendering``."""
    if not isinstance(rendering, Mapping) or rendering.get("media_type") != _MEDIA_TYPE:
        return False
    data, nodes = rendering.get("data"), rendering.get("nodes")
    if not isinstance(data, str) or not data.strip():
        return False
    if len(data.encode("utf-8")) > MAX_DRAWING_BYTES:
        return False
    if not all(
        _number(rendering.get(k)) and rendering[k] > 0 for k in ("width", "height")
    ):
        return False
    return isinstance(nodes, Mapping) and all(
        isinstance(box, (list, tuple)) and len(box) == 4 and all(map(_number, box))
        for box in nodes.values()
    )


def graph_renderer() -> Any | None:
    """The installed ``graph-render`` adapter (first by name), or ``None``."""
    found = sorted(
        (
            (name, adapter)
            for port, name, adapter in discover()
            if port == GRAPH_RENDER_PORT
        ),
        key=lambda item: item[0],
    )
    return found[0][1] if found else None


#: On-demand drawings by (renderer, graph, state, claim type): a page shows
#: the same graphs on every request, and drawing them is the slow part.
_DRAWN: OrderedDict[tuple[int, str], tuple[Any, Mapping]] = OrderedDict()
_DRAWN_MAX = 256


def _drawn_on_demand(entry: Mapping[str, Any], renderer: Any) -> Mapping | None:
    subject = json.dumps(
        [entry["graph"], entry.get("state"), entry.get("claim_type")],
        sort_keys=True,
        default=str,
    )
    # The cached value holds the renderer, so its id cannot be reused while
    # the entry lives.
    key = (id(renderer), hashlib.sha256(subject.encode("utf-8")).hexdigest())
    if key in _DRAWN:
        _DRAWN.move_to_end(key)
        return _DRAWN[key][1]
    rendering = _render(entry, renderer)
    if valid_rendering(rendering):
        _DRAWN[key] = (renderer, rendering)
        while len(_DRAWN) > _DRAWN_MAX:
            _DRAWN.popitem(last=False)
    return rendering


def _render(entry: Mapping[str, Any], renderer: Any) -> Mapping | None:
    try:
        rendering = renderer.render_graph(
            entry["graph"],
            {"state": entry.get("state"), "claim_type": entry.get("claim_type")},
        )
    except Exception as exc:  # noqa: BLE001 - a drawing never breaks the page
        log.warning(
            "graph-render adapter failed for %s: %s", entry.get("claim_id"), exc
        )
        return None
    if isinstance(rendering, Mapping) and "error" in rendering:
        log.warning("graph-render adapter: %s", rendering["error"])
        return None
    return rendering


def _node_label(node: Mapping[str, Any]) -> str:
    script = node.get("script")
    text = (
        script.get("file")
        if isinstance(script, Mapping) and script.get("file")
        else node["label"]
    )
    word = _KIND_WORD.get(node["kind"], "Node")
    failure = node.get("failure")
    broke = (
        f" (evidence broke here: {failure.get('kind')})"
        if isinstance(failure, Mapping)
        else ""
    )
    return f"{word} {text}{broke}"


def claim_drawing(
    entry: Mapping[str, Any], *, renderer: Any | None = None, on_demand: bool = False
) -> dict | None:
    """What to display for a packet/report *entry*'s graph, or ``None``.

    ``{"src": data URI, "width", "height", "engine",
    "nodes": [{"id", "index", "box": [x, y, w, h], "label"}]}`` where
    ``index`` is the node's position in ``graph.nodes`` and ``box`` is in the
    drawing's units. When the provider stacked sibling nodes into one box,
    ``"stacks": [{"id", "box", "members"}]`` lists them and each member's
    node also carries ``"stack"``, ``"text"`` (its path) and ``"hash"``.
    With *on_demand*, a graph that arrives undrawn is drawn by *renderer* (a
    ``graph-render`` adapter; default the installed one). Without it (the
    default), an undrawn graph returns ``None`` and the browser draws it from
    its data, so a page never waits on a server-side drawing.
    """
    graph = entry.get("graph")
    if not isinstance(graph, Mapping) or not graph.get("nodes"):
        return None
    rendering = graph.get("rendering")
    if not valid_rendering(rendering) and on_demand:
        renderer = renderer if renderer is not None else graph_renderer()
        rendering = _drawn_on_demand(entry, renderer) if renderer is not None else None
    if not valid_rendering(rendering):
        return None
    index = {node["id"]: i for i, node in enumerate(graph["nodes"])}
    encoded = base64.b64encode(rendering["data"].encode("utf-8")).decode("ascii")
    stacks = _stacks(rendering, index)
    stack_of = {member: s["id"] for s in stacks for member in s["members"]}
    drawing = {
        "src": f"data:{_MEDIA_TYPE};base64,{encoded}",
        "width": float(rendering["width"]),
        "height": float(rendering["height"]),
        "engine": rendering.get("engine"),
        "nodes": [
            {
                "id": node_id,
                "index": index[node_id],
                "box": [float(v) for v in box],
                "label": _node_label(graph["nodes"][index[node_id]]),
                **(
                    _member(graph["nodes"][index[node_id]], stack_of[node_id])
                    if node_id in stack_of
                    else {}
                ),
            }
            for node_id, box in rendering["nodes"].items()
            if node_id in index
        ],
    }
    if stacks:
        drawing["stacks"] = stacks
    return drawing


def _stacks(rendering: Mapping[str, Any], index: Mapping[str, int]) -> list[dict]:
    """The drawing's stacked boxes: ``[{"id", "box", "members"}]``.

    A provider may draw sibling nodes as one box (``rendering.stacks``:
    ``{stack id: [member node ids]}``; every member's box is the stacked
    box). Members that are not drawn nodes of the graph are dropped, a node
    belongs to one stack at most, and a stack needs two members; anything
    malformed is ignored and the members show as plain nodes.
    """
    stacks = rendering.get("stacks")
    if not isinstance(stacks, Mapping):
        return []
    boxes, taken, out = rendering["nodes"], set(), []
    for stack_id, members in stacks.items():
        if not isinstance(stack_id, str) or not isinstance(members, (list, tuple)):
            continue
        ids = [
            m
            for m in dict.fromkeys(m for m in members if isinstance(m, str))
            if m in index and m in boxes and m not in taken
        ]
        if len(ids) < 2:
            continue
        taken.update(ids)
        out.append(
            {"id": stack_id, "box": [float(v) for v in boxes[ids[0]]], "members": ids}
        )
    return out


def _member(node: Mapping[str, Any], stack_id: str) -> dict:
    """What a stack member shows when its stack is opened: path and digest."""
    script = node.get("script") if isinstance(node.get("script"), Mapping) else {}
    digest = script.get("hash") or node.get("hash")
    return {
        "stack": stack_id,
        "text": str(script.get("file") or node["label"]),
        "hash": digest if isinstance(digest, str) else None,
    }
