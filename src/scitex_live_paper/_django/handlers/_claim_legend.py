"""The claim registry's display legend, read from the request's bundle.

claims.json (schema owned by the claim registry, scitex-writer) carries the
colours its compiled PDF uses for claim states: ``display_palette``
(group -> hex), ``display_groups`` (status -> group) and ``legend.statuses``
(group, colour, label, and optionally ``meaning``: the label without the
group name). The reader paints its marks and its claim pane with
the same palette, so one state has one colour everywhere. Only well-formed
entries pass; anything else yields ``{}`` and the reader keeps its defaults.
An optional ``legend.attribution`` (``text``, ``url``: what provided the
marks) passes through when present, for the Key's small credit line.
"""

import json
import re

from .._evidence_files import ResourceError, ResourceReader

_HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")
_NAME = re.compile(r"^[a-z_]{1,32}$")
_HTTPS = re.compile(r"^https://[^\s\"'<>]{1,300}$")
_ADDRESS = re.compile(r"^[A-Za-z0-9.-]{1,100}(/[A-Za-z0-9._~-]{1,100}){0,4}$")
_SVG_ICON = re.compile(r"^data:image/svg\+xml;base64,[A-Za-z0-9+/]{1,16384}={0,2}$")
_LIMIT = 4_194_304


def read_claim_legend(bundle) -> dict:
    try:
        with ResourceReader(bundle.root) as reader:
            raw = json.loads(reader.read("claims.json", limit=_LIMIT))
    except (ResourceError, OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    palette = (
        {
            group: color.lstrip("#").lower()
            for group, color in (raw.get("display_palette") or {}).items()
            if isinstance(group, str)
            and _NAME.match(group)
            and isinstance(color, str)
            and _HEX.match(color)
        }
        if isinstance(raw.get("display_palette"), dict)
        else {}
    )
    groups = (
        {
            status: group
            for status, group in (raw.get("display_groups") or {}).items()
            if isinstance(status, str)
            and _NAME.match(status)
            and isinstance(group, str)
            and _NAME.match(group)
        }
        if isinstance(raw.get("display_groups"), dict)
        else {}
    )
    statuses = []
    legend = raw.get("legend")
    for entry in (legend.get("statuses") if isinstance(legend, dict) else None) or []:
        if not isinstance(entry, dict):
            continue
        status, label = entry.get("status"), entry.get("label")
        if isinstance(status, str) and _NAME.match(status) and isinstance(label, str):
            color = entry.get("color")
            meaning = entry.get("meaning")
            statuses.append(
                {
                    "status": status,
                    "label": label[:200],
                    "color": color.lstrip("#").lower()
                    if isinstance(color, str) and _HEX.match(color)
                    else None,
                    # The plain line without the state name, when written.
                    "meaning": meaning[:200] if isinstance(meaning, str) else None,
                }
            )
    if not (palette or groups or statuses):
        return {}
    out = {"display_palette": palette, "display_groups": groups, "statuses": statuses}
    attribution = _attribution(
        legend.get("attribution") if isinstance(legend, dict) else None
    )
    if attribution:
        out["attribution"] = attribution
    return out


def _attribution(raw) -> dict | None:
    """``legend.attribution``: what provided the marks, as one small line.

    The registry writes the text and its project page; the reader shows them
    as given, only when present. ``url`` is kept only when it is a plain
    https address, so a bundle cannot turn the line into another kind of link.
    ``icon`` (the tool's mark) is kept only as an inline base64 SVG data URI of
    bounded size; the reader draws it as a mask, so nothing is fetched or run.
    """
    if not isinstance(raw, dict):
        return None
    text = raw.get("text")
    if not isinstance(text, str) or not text.strip():
        return None
    url = raw.get("url")
    icon = raw.get("icon")
    address = raw.get("address")
    return {
        "text": " ".join(text.split())[:120],
        "url": url if isinstance(url, str) and _HTTPS.match(url) else None,
        "icon": icon if isinstance(icon, str) and _SVG_ICON.match(icon) else None,
        # The project page's short written form ("host/path"), shown as text.
        "address": address
        if isinstance(address, str) and _ADDRESS.match(address)
        else None,
    }
