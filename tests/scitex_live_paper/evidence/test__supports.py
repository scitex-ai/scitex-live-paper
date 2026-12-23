"""A sentence claim's direct supports, read from its 1.6.0 evidence graph.

Contract 1.6.0 (scitex-clew 0.56): a claim that rests on other claims has, in
its graph, one ``claim`` node per upstream claim or citation and an ``input``
node per pinned file, each with its own ``state``, joined to the claim's own
node by ``supports`` edges. The reader draws a line from the sentence to each
DIRECT support (the claims it names), so the map keeps only those.
"""

from __future__ import annotations

from scitex_live_paper.evidence._supports import claim_supports, direct_supports


def _sentence_graph():
    return {
        "nodes": [
            {
                "id": "c",
                "kind": "claim",
                "label": "conclusion",
                "state": "not_supported",
            },
            {"id": "s1", "kind": "claim", "label": "auc", "state": "supported"},
            {"id": "s2", "kind": "claim", "label": "fig2", "state": "not_supported"},
            {
                "id": "s3",
                "kind": "claim",
                "label": "cite:Smith2020",
                "state": "supported",
            },
            {
                "id": "s4",
                "kind": "input",
                "label": "config/train.yaml",
                "state": "supported",
            },
            # A support of a support: not drawn from the sentence.
            {"id": "s5", "kind": "claim", "label": "n_subjects", "state": "supported"},
        ],
        "edges": [
            {"source": "s1", "target": "c", "kind": "supports"},
            {"source": "s2", "target": "c", "kind": "supports"},
            {"source": "s3", "target": "c", "kind": "supports"},
            {"source": "s4", "target": "c", "kind": "supports"},
            {"source": "s5", "target": "s1", "kind": "supports"},
        ],
    }


def test_the_direct_supports_are_the_nodes_with_a_supports_edge_into_the_claim():
    # Arrange
    graph = _sentence_graph()
    # Act
    supports = direct_supports(graph)
    # Assert
    assert supports == [
        {"id": "auc", "kind": "claim", "state": "supported"},
        {"id": "fig2", "kind": "claim", "state": "not_supported"},
        {"id": "cite:Smith2020", "kind": "citation", "state": "supported"},
        {"id": "config/train.yaml", "kind": "file", "state": "supported"},
    ]


def test_a_provenance_graph_without_supports_edges_has_no_supports():
    # Arrange: an ordinary value claim's graph (output -> claim, no kind).
    graph = {
        "nodes": [
            {"id": "o", "kind": "output", "label": "r.json"},
            {"id": "c", "kind": "claim", "label": "v"},
        ],
        "edges": [{"source": "o", "target": "c"}],
    }
    # Act
    supports = direct_supports(graph)
    # Assert
    assert supports == []


def test_a_support_named_twice_is_listed_once():
    # Arrange
    graph = _sentence_graph()
    graph["edges"].append({"source": "s1", "target": "c", "kind": "supports"})
    # Act
    ids = [s["id"] for s in direct_supports(graph)]
    # Assert
    assert ids == ["auc", "fig2", "cite:Smith2020", "config/train.yaml"]


def test_a_support_without_a_state_reads_as_not_stated():
    # Arrange
    graph = _sentence_graph()
    del graph["nodes"][1]["state"]
    # Act
    state = direct_supports(graph)[0]["state"]
    # Assert
    assert state is None


def test_the_map_names_only_claims_that_rest_on_others():
    # Arrange
    claims = [
        {"claim_id": "conclusion", "graph": _sentence_graph()},
        {"claim_id": "auc", "graph": {"nodes": [], "edges": []}},
        {"claim_id": "bare", "graph": None},
    ]
    # Act
    supports = claim_supports(claims)
    # Assert
    assert list(supports) == ["conclusion"]


def test_a_number_read_from_its_own_file_rests_on_no_other_claim():
    # Arrange: scitex-clew joins a value to the file it was read from.
    graph = {
        "nodes": [
            {"id": "f4", "kind": "output", "label": "results/summary.json"},
            {"id": "c", "kind": "claim", "label": "lowest"},
        ],
        "edges": [{"source": "f4", "target": "c", "kind": "supports"}],
    }
    # Act
    supports = claim_supports([{"claim_id": "lowest", "graph": graph}])
    # Assert
    assert supports == {}
