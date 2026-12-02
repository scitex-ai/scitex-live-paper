"""Port ``Protocol``s — the injection points of the neutral core.

Four ports. The three render ports take the loaded :class:`Bundle` plus a target id
and returns a JSON-plain mapping (never a Django response — the
dispatcher wraps). A port method that cannot serve its target returns
``{"error": ...}``; the dispatcher maps that to the documented HTTP
status (404 unknown target, 500 adapter failure). Adapters raise
only for programmer errors.

Port names (registry keys): ``"figure"``, ``"snippet"``,
``"claim-graph"``, ``"evidence"``, ``"graph-render"``. The evidence port is
the evidence-provider contract (docs/evidence-provider-contract.md): it takes
a project root instead of a bundle and returns an evidence report. The
graph-render port draws a contract evidence graph that arrived without a
drawing; live-paper itself never draws claim graphs, it only displays them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from ..bundle import Bundle

#: Registry keys for the three ports.
FIGURE_PORT = "figure"
SNIPPET_PORT = "snippet"
CLAIM_GRAPH_PORT = "claim-graph"
EVIDENCE_PORT = "evidence"
GRAPH_RENDER_PORT = "graph-render"

PORT_NAMES = (
    FIGURE_PORT,
    SNIPPET_PORT,
    CLAIM_GRAPH_PORT,
    EVIDENCE_PORT,
    GRAPH_RENDER_PORT,
)


@runtime_checkable
class FigurePort(Protocol):
    """Re-render one live figure from its data/code blob."""

    def render_figure(
        self,
        bundle: Bundle,
        figure_id: str,
        options: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...


@runtime_checkable
class SnippetPort(Protocol):
    """Render an HTML/code snippet for hover evidence."""

    def render_snippet(
        self,
        bundle: Bundle,
        ref: str,
        options: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...


@runtime_checkable
class ClaimGraphPort(Protocol):
    """Render the claim subgraph around one claim."""

    def render_claim_graph(
        self,
        bundle: Bundle,
        claim_id: str,
        options: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...


@runtime_checkable
class EvidencePort(Protocol):
    """An evidence provider (contract ``scitex-live-paper.evidence-report`` v1).

    ``evidence_report`` returns an evidence report for the REGISTERED claims
    of the project at *project_root* (all of them when *claim_ids* is None).
    A provider MAY also implement ``evidence_graph(project_root, claim_id,
    options) -> Mapping | None``; live-paper calls it on demand for claims
    whose report entry omits ``graph``.
    """

    def evidence_report(
        self,
        project_root: str,
        claim_ids: Sequence[str] | None,
        options: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...


@runtime_checkable
class GraphRenderPort(Protocol):
    """Draw a contract evidence graph (contract 1.4.0 ``graph.rendering``).

    *graph* is a report entry's ``graph`` (``nodes`` / ``edges``); *options*
    carries the claim's ``state`` and ``claim_type``. Returns a rendering
    (``media_type`` ``image/svg+xml``, ``data``, ``width``, ``height``,
    ``nodes``: node id -> ``[x, y, w, h]``) or ``{"error": ...}``.
    """

    def render_graph(
        self,
        graph: Mapping[str, Any],
        options: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...
