"""Fragment envelopes (§4 evidence-popup surface contract).

The core positions the popup and draws the chrome; the FRAGMENT
inside comes from the port. Provenance links
(figure-to-data/code) are MANDATORY on popups — a fragment without
provenance is a rendering bug, and :func:`popup_fragment` raises
for it instead of emitting a dead-end popup.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: The media type of a ``data:`` image the fragment embeds.
_DATA_URI = re.compile(r"""\bsrc\s*=\s*["']data:([\w.+-]+/[\w.+-]+)[;,]""", re.I)


@dataclass(frozen=True)
class ProvenanceLink:
    """One figure-to-data/code trace entry.

    ``href`` is a ready URL (``""`` for a label-only entry). ``path`` names
    a project-relative file instead: the core resolves it to the host's file
    page for the request (``api/port`` handler) and drops it from the
    response, so an adapter never builds host URLs or relative links.
    """

    label: str
    href: str = ""
    path: str | None = None


def popup_fragment(
    title: str,
    html: str,
    provenance: Sequence[ProvenanceLink | Mapping[str, str]],
) -> Mapping[str, Any]:
    """Build the ``{title, html, provenance}`` popup envelope."""
    links = [
        link if isinstance(link, ProvenanceLink) else ProvenanceLink(**link)
        for link in provenance
    ]
    if not links:
        raise ValueError("popup_fragment requires at least one provenance link")
    return {
        "title": title,
        "html": html,
        "provenance": [
            {
                "label": link.label,
                "href": link.href,
                **({"path": link.path} if link.path else {}),
            }
            for link in links
        ],
    }


def figure_fragment(
    figure_id: str,
    svg_or_html: str,
    provenance: Sequence[ProvenanceLink | Mapping[str, str]],
    *,
    mime: str | None = None,
) -> Mapping[str, Any]:
    """Build the figure-port fragment envelope.

    ``mime`` names the figure's media type. Left out, it is read from the
    fragment: inline ``<svg>`` markup is ``image/svg+xml``, an embedded
    ``data:`` image has the type its URI declares, anything else is
    ``text/html`` -- never a type the figure does not have.
    """
    if mime is None:
        mime = _figure_mime(svg_or_html)
    popup = popup_fragment(
        title=f"figure:{figure_id}", html=svg_or_html, provenance=provenance
    )
    return {"figure_id": figure_id, "mime": mime, **popup}


def _figure_mime(fragment_html: str) -> str:
    """The media type of the figure a fragment's markup carries."""
    if fragment_html.lstrip().lower().startswith(("<svg", "<?xml")):
        return "image/svg+xml"
    found = _DATA_URI.search(fragment_html)
    return found.group(1).lower() if found else "text/html"
