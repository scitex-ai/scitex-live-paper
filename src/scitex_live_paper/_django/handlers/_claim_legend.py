"""The claim registry's display legend, read from the request's bundle.

claims.json (schema owned by the claim registry, scitex-writer) carries the
colours its compiled PDF uses for claim states: ``display_palette``
(group -> hex), ``display_groups`` (status -> group) and ``legend.statuses``
(group, colour, label, and optionally ``meaning``: the label without the
group name). The reader paints its marks and its claim pane with
the same palette, so one state has one colour everywhere. Only well-formed
entries pass; anything else yields ``{}`` and the reader keeps its defaults.
"""

import json
import re

from .._evidence_files import ResourceError, ResourceReader

_HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")
_NAME = re.compile(r"^[a-z_]{1,32}$")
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
                    # The plain line alone (scitex-clew >= 0.46), else None.
                    "meaning": meaning[:200] if isinstance(meaning, str) else None,
                }
            )
    if not (palette or groups or statuses):
        return {}
    return {"display_palette": palette, "display_groups": groups, "statuses": statuses}
