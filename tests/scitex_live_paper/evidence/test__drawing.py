"""The display slot: a claim graph is shown from a drawing, never drawn here.

Real collaborators only: the graph-render adapters below are hand-written
port implementations, passed in as the production code allows.
"""

from __future__ import annotations

import base64

from scitex_live_paper.evidence import MAX_DRAWING_BYTES, claim_drawing, valid_rendering
from scitex_live_paper.ports import Registry
from scitex_live_paper.ports.protocols import GRAPH_RENDER_PORT, GraphRenderPort

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 4"/>'
GRAPH = {
    "nodes": [
        {
            "id": "p",
            "kind": "process",
            "label": "run-1",
            "script": {"file": "scripts/a.py", "hash": "0123456789ab"},
        },
        {
            "id": "f",
            "kind": "output",
            "label": "out.json",
            "failure": {"kind": "changed", "detail": "hash differs"},
        },
        {"id": "c", "kind": "claim", "label": "k"},
    ],
    "edges": [{"source": "p", "target": "f"}, {"source": "f", "target": "c"}],
}
RENDERING = {
    "media_type": "image/svg+xml",
    "data": SVG,
    "width": 10,
    "height": 4,
    "nodes": {
        "p": [0, 0, 2, 2],
        "f": [4, 0, 2, 2],
        "c": [8, 0, 2, 2],
        "ghost": [0, 0, 1, 1],
    },
    "engine": "test 1",
}


class Draws:
    """A graph-render adapter that records what it was asked to draw."""

    def __init__(self, result=None):
        self.calls = []
        self.result = RENDERING if result is None else result

    def render_graph(self, graph, options):
        self.calls.append(dict(options))
        return self.result


class Breaks:
    def render_graph(self, graph, options):
        raise RuntimeError("engine crashed")


def _entry(graph, **extra):
    return {
        "claim_id": "k",
        "state": "supported",
        "claim_type": "value",
        "graph": graph,
        **extra,
    }


def test_a_pre_drawn_graph_is_shown_as_its_svg():
    # Arrange
    entry = _entry({**GRAPH, "rendering": RENDERING})
    # Act
    drawing = claim_drawing(entry, on_demand=False)
    svg = base64.b64decode(drawing["src"].split(",", 1)[1]).decode()
    # Assert
    assert (drawing["src"].startswith("data:image/svg+xml;base64,"), svg) == (True, SVG)


def test_each_drawn_node_maps_to_its_graph_node_and_unknown_boxes_drop():
    # Arrange
    entry = _entry({**GRAPH, "rendering": RENDERING})
    # Act
    nodes = claim_drawing(entry, on_demand=False)["nodes"]
    # Assert
    assert [(n["id"], n["index"]) for n in nodes] == [("p", 0), ("f", 1), ("c", 2)]


def test_node_labels_name_the_script_and_where_evidence_broke():
    # Arrange
    entry = _entry({**GRAPH, "rendering": RENDERING})
    # Act
    labels = [n["label"] for n in claim_drawing(entry, on_demand=False)["nodes"]]
    # Assert
    assert labels == [
        "Run scripts/a.py",
        "Output out.json (evidence broke here: changed)",
        "Claim k",
    ]


def test_an_undrawn_graph_is_drawn_by_the_graph_render_port():
    # Arrange
    renderer = Draws()
    # Act
    drawing = claim_drawing(_entry(GRAPH), renderer=renderer, on_demand=True)
    # Assert
    assert (drawing["engine"], renderer.calls) == (
        "test 1",
        [{"state": "supported", "claim_type": "value"}],
    )


def test_the_same_graph_is_drawn_once_per_renderer():
    # Arrange
    renderer = Draws()
    entry = _entry({**GRAPH, "summary": "cache probe"})
    # Act
    claim_drawing(entry, renderer=renderer, on_demand=True)
    claim_drawing(entry, renderer=renderer, on_demand=True)
    # Assert
    assert len(renderer.calls) == 1


def test_a_renderer_error_means_no_drawing():
    # Arrange
    renderer = Draws(result={"error": "no engine"})
    # Act
    drawing = claim_drawing(_entry(GRAPH), renderer=renderer, on_demand=True)
    # Assert
    assert drawing is None


def test_a_crashing_renderer_means_no_drawing():
    # Arrange
    renderer = Breaks()
    # Act
    drawing = claim_drawing(_entry(GRAPH), renderer=renderer, on_demand=True)
    # Assert
    assert drawing is None


def test_on_demand_false_never_calls_a_renderer():
    # Arrange
    renderer = Draws()
    # Act
    claim_drawing(_entry(GRAPH), renderer=renderer, on_demand=False)
    # Assert
    assert renderer.calls == []


def test_an_invalid_report_rendering_is_redrawn():
    # Arrange: a rendering of another media type is not shown.
    renderer = Draws()
    entry = _entry({**GRAPH, "rendering": {**RENDERING, "media_type": "text/html"}})
    # Act
    claim_drawing(entry, renderer=renderer, on_demand=True)
    # Assert
    assert len(renderer.calls) == 1


def test_an_oversized_drawing_is_refused():
    # Arrange
    rendering = {**RENDERING, "data": "<svg>" + "x" * MAX_DRAWING_BYTES + "</svg>"}
    # Act
    ok = valid_rendering(rendering)
    # Assert
    assert ok is False


def test_a_box_must_have_four_finite_numbers():
    # Arrange
    rendering = {**RENDERING, "nodes": {"p": [0, 0, float("nan"), 1]}}
    # Act
    ok = valid_rendering(rendering)
    # Assert
    assert ok is False


def test_no_graph_means_no_drawing():
    # Arrange
    entry = _entry(None)
    # Act
    drawing = claim_drawing(entry, renderer=Draws())
    # Assert
    assert drawing is None


def test_graph_render_is_a_registrable_port():
    # Arrange
    registry = Registry()
    adapter = Draws()
    # Act
    registry.register(GRAPH_RENDER_PORT, adapter, name="test")
    # Assert
    assert isinstance(registry.resolve(GRAPH_RENDER_PORT, name="test"), GraphRenderPort)


# -- stacked sibling nodes (one drawn box, every member kept) ---------------

STACKED_GRAPH = {
    "nodes": [
        {"id": "p", "kind": "process", "label": "run-1"},
        *(
            {
                "id": f"r{i}",
                "kind": "input",
                "label": f"data/raw/{name}.csv",
                "hash": "sha256:" + name * 12,
            }
            for i, name in enumerate("abc")
        ),
        {"id": "c", "kind": "claim", "label": "k"},
    ],
    "edges": [],
}
STACK_BOX = [0, 0, 4, 2]
STACKED = {
    **RENDERING,
    "nodes": {
        "p": [5, 0, 2, 2],
        "r0": STACK_BOX,
        "r1": STACK_BOX,
        "r2": STACK_BOX,
        "c": [8, 0, 2, 2],
    },
    "stacks": {"stack:f1": ["r0", "r1", "r2"]},
}


def test_a_stacked_box_is_listed_with_its_members_in_order():
    # Arrange
    entry = _entry({**STACKED_GRAPH, "rendering": STACKED})
    # Act
    stacks = claim_drawing(entry, on_demand=False)["stacks"]
    # Assert
    assert stacks == [
        {"id": "stack:f1", "box": [0.0, 0.0, 4.0, 2.0], "members": ["r0", "r1", "r2"]}
    ]


def test_a_stack_member_carries_its_path_and_digest():
    # Arrange
    entry = _entry({**STACKED_GRAPH, "rendering": STACKED})
    # Act
    member = claim_drawing(entry, on_demand=False)["nodes"][1]
    # Assert
    assert (member["stack"], member["text"], member["hash"]) == (
        "stack:f1",
        "data/raw/a.csv",
        "sha256:" + "a" * 12,
    )


def test_a_drawing_without_stacks_keeps_its_old_shape():
    # Arrange
    entry = _entry({**GRAPH, "rendering": RENDERING})
    # Act
    drawing = claim_drawing(entry, on_demand=False)
    # Assert
    assert ("stacks" in drawing, sorted(drawing["nodes"][0])) == (
        False,
        ["box", "id", "index", "label"],
    )


def test_a_malformed_or_single_member_stack_is_ignored():
    # Arrange: unknown members drop, and one member left is no stack.
    rendering = {
        **STACKED,
        "stacks": {"stack:f1": ["r0", "ghost"], "stack:f2": "r1", 3: ["r1", "r2"]},
    }
    entry = _entry({**STACKED_GRAPH, "rendering": rendering})
    # Act
    drawing = claim_drawing(entry, on_demand=False)
    # Assert
    assert ("stacks" in drawing, valid_rendering(rendering)) == (False, True)
