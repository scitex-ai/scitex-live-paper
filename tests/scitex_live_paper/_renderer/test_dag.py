"""An author's interpretation is drawn as an explicit, labelled incoming edge."""

from scitex_live_paper._renderer.dag import graph_to_mermaid

GRAPH = {
    "nodes": [
        {"id": "raw", "label": "data.csv", "kind": "input", "author_registered": True},
        {"id": "result", "label": "result.json", "kind": "output"},
        {"id": "verified", "label": "The recorded value is above 0.5", "kind": "claim"},
        {"id": "interpreted", "label": "The method is reliable", "kind": "claim"},
    ],
    "edges": [
        {"source": "result", "target": "verified"},
        {
            "source": "result",
            "target": "interpreted",
            "relation": "author_interpretation",
        },
    ],
}


def test_author_interpretation_is_an_explicit_incoming_edge():
    # Arrange
    expected = [
        "n1 --> n2",
        "n1 -->|Author interpretation| n3",
        'n0[/"Input · ✒ Author-registered source<br/>data.csv"/]:::author_source',
        'n2{{"Claim<br/>The recorded value is above 0.5"}}:::supported',
        'n3{{"Claim · ✒ Author interpretation<br/>The method is reliable"}}:::supported',
    ]
    # Act
    source, _ = graph_to_mermaid(GRAPH, state="supported")
    # Assert
    assert [line for line in expected if line not in source] == []
