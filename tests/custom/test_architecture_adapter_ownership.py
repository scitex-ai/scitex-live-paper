"""The architecture reference assigns the evidence adapter to the provider.

Live Paper never imports an evidence provider. The provider owns its adapter and
registers it under the ``scitex.livepaper.renderers`` entry point, returning the
versioned evidence-report contract. The reference (and the Sphinx page built
from it) must not describe a provider connector owned by Live Paper.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "scitex_live_paper"
REFERENCE = SRC / "_skills" / "scitex-live-paper" / "references" / "architecture.md"
BUILT = SRC / "_sphinx_html" / "architecture.html"

#: Phrases that put a provider connector inside Live Paper.
LIVE_PAPER_OWNED_CONNECTOR = re.compile(
    r"Clew connector|Live Paper to Clew|integrates Clew through its connector",
    re.IGNORECASE,
)


def _ownership_row(text: str) -> str:
    return next(
        line for line in text.splitlines() if line.startswith("| Clew to Live Paper")
    )


def test_reference_assigns_no_provider_connector_to_live_paper():
    # Arrange
    text = REFERENCE.read_text(encoding="utf-8")
    # Act
    found = LIVE_PAPER_OWNED_CONNECTOR.findall(text)
    # Assert
    assert found == []


def test_reference_places_the_evidence_adapter_in_the_provider_by_entry_point():
    # Arrange
    text = REFERENCE.read_text(encoding="utf-8")
    # Act
    row = _ownership_row(text)
    # Assert
    assert "scitex.livepaper.renderers" in row and "| Clew (" in row


def test_built_sphinx_page_matches_the_reference():
    # Arrange
    html = BUILT.read_text(encoding="utf-8")
    # Act
    found = LIVE_PAPER_OWNED_CONNECTOR.findall(html)
    # Assert
    assert found == []
