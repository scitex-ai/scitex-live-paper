"""Live verification: is each claim still backed by the source it cites?

The bundle's ``claims.json`` states, per claim, the file the value came from
(``source_file``) and that file's SHA-256 when the paper was built
(``source_hash``). :func:`check_claims` re-reads those files NOW and answers,
per claim, one of four states:

``verified``
    The cited file is there and has the cited hash (and the provider's
    evidence report, when there is one, does not contradict the value).
    ``checked`` says how far: ``"value"`` when a report compared the number
    with its source, ``"source"`` when only the file is known to be unchanged
    (also where the report supports the claim at its first level only).
``source_changed``
    The cited file is there but its bytes differ from the cited hash.
``source_missing``
    The cited file cannot be found where it should be: the bundle records it
    as shipped (``provenance.yaml`` session inputs/outputs), or the host gave
    the project root and it is in neither place. A file that is neither
    shipped nor reachable (no project here) is ``unchecked`` with
    ``checked: "unavailable"`` (not looked at again here), not missing.
``value_mismatch``
    The file is unchanged but the provider's evidence report says the value
    at the cited location is not the stated one (report state
    ``not_supported``).

A claim that cites no file or no hash is ``unchecked`` (nothing to re-check;
``checked: "no_file"`` when the provider's report supports it through other claims),
and so is one the provider's report could not check (``not_checkable``): an
unchanged file is no evidence for its number.

Separately, a claim whose bundle copy is intact may name the project file it
was copied from (``project_source``, a provider field kept in
``Claim.extras``). When the host gives the project root, that file is hashed
too: a different hash means the project has a newer version of the source
(``update.state == "changed"``), a vanished file ``"missing"``. The paper
itself stays as it was: a newer version is built as a new paper version,
never written over this one.

Hashes are SHA-256 hex; a registry's shortened form (a prefix of at least
16 characters, e.g. 32) is accepted as a prefix of the full digest. Every file is opened through
the descriptor-rooted :class:`~._django._evidence_files.ResourceReader`
beneath its authorized root, and each digest is kept per worker under the
opened file's device, inode, size and modification time, so a periodic
re-check reads only the files that changed.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from collections import OrderedDict
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .._django._evidence_files import ResourceError, ResourceReader
from ._packet import verification_block
from ._states import NOT_CHECKABLE, SUPPORTED

__all__ = [
    "LIVE_CHECK_TRIGGERS",
    "LIVE_STATUS_SCHEMA",
    "STATES",
    "LIVE_CHECK_LEVELS",
    "check_claims",
    "normalize_levels",
    "normalize_triggers",
]

#: Verification levels the 再確認 button may ask for unless the host enables
#: more (``BundleContext.live_check_levels``): 1 the link (each source file
#: still has its recorded hash), 2 the value re-read at its place. 3 (re-run
#: the computation) and 4 (rebuild its container) are costly; the reader shows
#: them as not available until the host turns them on.
LIVE_CHECK_LEVELS = (1, 2)
_LEVEL_RANGE = range(1, 5)


def normalize_levels(levels) -> list[int]:
    """The host's levels as sorted ints in 1..4; ``None`` → (1, 2). Level 1 is always there."""
    if levels is None:
        return list(LIVE_CHECK_LEVELS)
    if isinstance(levels, (str, int)):
        levels = str(levels).split(",")
    found = {1}
    for raw in levels:
        try:
            level = int(str(raw).strip().upper().removeprefix("L"))
        except ValueError:
            continue
        if level in _LEVEL_RANGE:
            found.add(level)
    return sorted(found)

LIVE_STATUS_SCHEMA = "scitex-live-paper.live-status/v1"

#: When the reader re-checks, unless the host says otherwise
#: (``BundleContext.live_check_triggers``): on open, when the tab becomes
#: visible or focused, and from its 再確認 button. No fixed interval.
LIVE_CHECK_TRIGGERS = ("open", "visible", "focus", "button")
_TRIGGER_NAMES = frozenset(LIVE_CHECK_TRIGGERS)
_TRIGGER_ALIASES = {"manual": "button"}
#: ``interval:<sec>`` bounds: no faster than 5 s, no slower than a day.
_INTERVAL_BOUNDS = (5, 86_400)
_DEFAULT_INTERVAL = 30


def normalize_triggers(triggers) -> list[str]:
    """The host's trigger list in canonical form; ``None`` → the default.

    Accepts the names in :data:`LIVE_CHECK_TRIGGERS`, ``"manual"`` (the same
    as ``"button"``) and ``"interval:<sec>"`` (a bare ``"interval"`` is 30 s;
    seconds are clamped to 5 s .. 1 day). Unknown names are dropped; order and
    duplicates do not matter. A string is read as a comma-separated list.
    """
    if triggers is None:
        return list(LIVE_CHECK_TRIGGERS)
    if isinstance(triggers, str):
        triggers = triggers.split(",")
    found: list[str] = []
    for raw in triggers:
        name = str(raw).strip().lower()
        name = _TRIGGER_ALIASES.get(name, name)
        if name == "interval" or name.startswith("interval:"):
            seconds = name.partition(":")[2] or str(_DEFAULT_INTERVAL)
            try:
                value = int(float(seconds))
            except ValueError:
                continue
            low, high = _INTERVAL_BOUNDS
            name = f"interval:{min(max(value, low), high)}"
            found = [t for t in found if not t.startswith("interval:")]
        elif name not in _TRIGGER_NAMES:
            continue
        if name not in found:
            found.append(name)
    return found

#: Per-claim states, in the order the reader counts them.
STATES = ("verified", "source_changed", "source_missing", "value_mismatch", "unchecked")

#: The states that break the chain from a paper to its sources.
_BROKEN = frozenset({"source_changed", "source_missing", "value_mismatch"})

#: The report state that contradicts the stated value.
_CONTRADICTED = "not_supported"

#: The shortest hash accepted as a prefix of the full digest (shortened forms are often 32).
_MIN_HASH_CHARS = 16

_DIGESTS: OrderedDict = OrderedDict()
_DIGESTS_LOCK = threading.Lock()
_MAX_DIGESTS = 4096


class _Absent(Exception):
    """The file is not beneath the root (404)."""


def _file_digest(reader: ResourceReader, name: str) -> str:
    """SHA-256 hex of *name* beneath the reader's root; :class:`_Absent` if absent."""
    try:
        with reader.open_regular_file(name) as stream:
            info = os.fstat(stream.fileno())
            key = (str(reader.root), name, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
            with _DIGESTS_LOCK:
                if key in _DIGESTS:
                    _DIGESTS.move_to_end(key)
                    return _DIGESTS[key]
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                digest.update(chunk)
    except ResourceError as error:
        if error.status == 404:
            raise _Absent(name) from None
        raise
    value = digest.hexdigest()
    with _DIGESTS_LOCK:
        _DIGESTS[key] = value
        while len(_DIGESTS) > _MAX_DIGESTS:
            _DIGESTS.popitem(last=False)
    return value


def _same_hash(cited: str, current: str) -> bool:
    """True when *cited* is the full digest or a shortened prefix of it."""
    cited = cited.strip().lower()
    if cited.startswith("sha256:"):
        cited = cited[len("sha256:"):]
    return len(cited) >= _MIN_HASH_CHARS and current.startswith(cited)


def _relative(name: Any) -> str | None:
    """A non-empty relative path, else None (absolute paths cite no root)."""
    if not isinstance(name, str) or not name.strip():
        return None
    if Path(name).is_absolute():
        return None
    return name


def _locate(readers: Iterable[ResourceReader], name: str) -> str:
    """The digest of *name* under the first root that holds it."""
    for reader in readers:
        try:
            return _file_digest(reader, name)
        except _Absent:
            continue
    raise _Absent(name)


def _report_states(report: Mapping[str, Any] | None) -> dict[str, Mapping[str, Any]]:
    claims = report.get("claims") if isinstance(report, Mapping) else None
    return {
        entry["claim_id"]: entry
        for entry in claims or ()
        if isinstance(entry, Mapping) and isinstance(entry.get("claim_id"), str)
    }


def _shipped(provenance: Any) -> set[str]:
    """Paths ``provenance.yaml`` records inside the bundle (session inputs/outputs)."""
    sessions = provenance.get("sessions") if isinstance(provenance, Mapping) else None
    found: set[str] = set()
    for session in (sessions or {}).values() if isinstance(sessions, Mapping) else ():
        if not isinstance(session, Mapping):
            continue
        for key in ("inputs", "outputs"):
            for entry in session.get(key) or ():
                path = entry.get("path") if isinstance(entry, Mapping) else entry
                if isinstance(path, str):
                    found.add(path)
    return found


def _compared(entry: Mapping[str, Any]) -> bool:
    """Whether the report compared the claim's value with its source (level 2 or deeper).

    A provider that names no level compared what it calls supported. At level 1 it
    knows the file for the recorded one, and no more.
    """
    block = verification_block(entry.get("verification"))
    return block is None or block["achieved_level"] >= 2


def _apply_live(result: dict[str, Any], entry: Mapping[str, Any], claim) -> dict[str, Any]:
    """The claim's state from the provider's live report (its sources re-read now).

    A live entry is an evidence-report claim plus ``update``: ``{"source",
    "state": "same" | "changed" | "missing", "cited_hash", "current_hash",
    "stated_value", "current_value"}``. Its ``state`` is the value check
    against the project's current source: ``not_supported`` → the value
    differs (``value_mismatch``, with both numbers); a changed source whose
    place cannot be re-read → ``source_changed``; a vanished one →
    ``source_missing``. A changed or missing source is also an ``update``
    (old → new numbers), unless the value it holds is still the stated one.
    """
    update = entry.get("update") if isinstance(entry.get("update"), Mapping) else {}
    source_state = update.get("state")
    state = entry.get("state")
    reason = str(entry.get("reason") or "")
    stated = update.get("stated_value", entry.get("stated_value", claim.claim_value))
    result["live"] = True
    if source_state == "missing":
        result.update(status="source_missing", reason=reason or "The source is no longer in the project.")
    elif state == _CONTRADICTED:
        result.update(status="value_mismatch", reason=reason or "The source holds another value.",
                      stated_value=stated, source_value=update.get("current_value"))
    elif source_state == "changed" and not (state == SUPPORTED and _compared(entry)):
        result.update(status="source_changed", reason=reason or "The source changed.")
    elif state == NOT_CHECKABLE:
        result.update(status="unchecked", reason=reason or "The number could not be checked.")
    elif state == SUPPORTED:
        compared = _compared(entry)
        result.update(status="verified", checked="value" if compared else "source",
                      reason=reason or ("Re-read from the current source." if compared else "The source is unchanged."))
    elif source_state == "same":
        # No evidence graph, or a state this version does not know: only the file was compared.
        result.update(status="verified", checked="source", reason=reason or "The source is unchanged.")
    else:
        result.update(status="unchecked", reason=reason or "The number could not be checked.")
    if source_state in ("changed", "missing") and result["status"] != "verified":
        result["update"] = {
            "source": update.get("source"),
            "state": source_state,
            "cited_hash": update.get("cited_hash"),
            "current_hash": update.get("current_hash"),
            "cited_value": stated,
            "current_value": update.get("current_value"),
        }
    return result


def _check_one(claim, readers, project, reported, shipped=frozenset(), live=None) -> dict[str, Any]:
    live = live or {}
    source = _relative(claim.source_file)
    cited = claim.source_hash
    result: dict[str, Any] = {
        "claim_id": claim.claim_id,
        "source_file": claim.source_file,
        "cited_hash": cited,
    }
    made = reported.get(claim.claim_id)
    if made is not None and made.get("state") == SUPPORTED:
        # What the paper's own report compared, for a reader without the sources.
        result["reported"] = "value" if _compared(made) else "source"
    if isinstance(claim.source_file, str) and Path(claim.source_file).is_absolute():
        # An older provider wrote the path on the author's machine, which nothing here may follow.
        return {**result, "status": "unchecked", "checked": "unavailable",
                "reason": "The source is named by its place on the author's machine and is not available here."}
    if source is None or not isinstance(cited, str) or not cited.strip():
        entry = reported.get(claim.claim_id)
        if source is None and entry is not None and entry.get("state") == SUPPORTED:
            # A sentence or a table resting on other claims: those are re-checked, each on its own.
            return {**result, "status": "unchecked", "checked": "no_file",
                    "reason": "The claim cites no file of its own; it rests on other claims."}
        return {**result, "status": "unchecked", "reason": "The claim cites no source file and hash."}
    try:
        current = _locate(readers, source)
    except _Absent:
        if project is None and source not in shipped:
            # Neither shipped with the paper nor a project to look in: the
            # source is out of reach here, which is not evidence it is gone.
            return {**result, "status": "unchecked", "checked": "unavailable",
                    "reason": f"{source} is not shipped with the paper and the project is not available here."}
        return {**result, "status": "source_missing", "reason": f"{source} cannot be found."}
    except ResourceError as error:
        return {**result, "status": "unchecked", "reason": f"{source} cannot be read ({error})."}
    result["current_hash"] = current
    if not _same_hash(cited, current):
        return {**result, "status": "source_changed",
                "reason": f"{source} has changed since the paper was built."}
    live_entry = live.get(claim.claim_id)
    if live_entry is not None:
        return _apply_live(result, live_entry, claim)
    entry = reported.get(claim.claim_id)
    if entry is not None and entry.get("state") == _CONTRADICTED:
        result.update(status="value_mismatch",
                      reason=str(entry.get("reason") or "The source holds another value."))
        source_entry = entry.get("source")
        if isinstance(source_entry, Mapping) and "value" in source_entry:
            result["source_value"] = source_entry["value"]
        result["stated_value"] = entry.get("stated_value", claim.claim_value)
    elif entry is not None and entry.get("state") == NOT_CHECKABLE:
        result.update(status="unchecked", reason=str(entry.get("reason") or "The number could not be checked."))
    elif entry is not None and entry.get("state") == SUPPORTED:
        compared = _compared(entry)
        result.update(status="verified", checked="value" if compared else "source",
                      reason=str(entry.get("reason") or ("The number was compared with its source." if compared
                                                         else "The source file has the cited hash.")))
    else:
        result.update(status="verified", checked="source", reason="The source file has the cited hash.")
    update = _upstream(claim, cited, project)
    if update is not None:
        result["update"] = update
    return result


def _upstream(claim, cited: str, project: ResourceReader | None) -> dict[str, Any] | None:
    """The project file the bundle copy came from, when it is no longer the same."""
    name = _relative(claim.extras.get("project_source"))
    if project is None or name is None:
        return None
    try:
        current = _file_digest(project, name)
    except _Absent:
        return {"source": name, "state": "missing"}
    except ResourceError:
        return None
    if _same_hash(cited, current):
        return None
    return {"source": name, "state": "changed", "cited_hash": cited, "current_hash": current}


def _concerning_the_paper(claims) -> set[str]:
    """Claims whose source matters to this version of the paper.

    Those standing in its text (or not known to be absent), and those they rest
    on through ``supports``, also when these stand in the text no longer.
    """
    by_id = {claim.claim_id: claim for claim in claims}
    waiting = [claim.claim_id for claim in claims if claim.in_text is not False]
    found: set[str] = set()
    while waiting:
        claim_id = waiting.pop()
        if claim_id in found or claim_id not in by_id:
            continue
        found.add(claim_id)
        supports = by_id[claim_id].extras.get("supports")
        if isinstance(supports, list):
            waiting += [name for name in supports if isinstance(name, str)]
    return found


def check_claims(
    bundle,
    *,
    project_root: str | Path | None = None,
    report: Mapping[str, Any] | None = None,
    live: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Re-check every claim of *bundle* against its cited source, now.

    Parameters
    ----------
    bundle
        A loaded :class:`scitex_live_paper.bundle.Bundle`.
    project_root
        The host-authorized project directory. Cited files are looked up in
        the bundle first, then here; a claim's ``project_source`` is looked
        up here only. ``None`` → bundle only, and no update check.
    report
        The provider's parsed evidence report (``scitex-live-paper.evidence-
        report``), read fresh by the caller; its ``not_supported`` claims
        whose source is unchanged are ``value_mismatch``.
    live
        The provider's live report (``evidence-report.live.json``: the same
        contract, ``"live": true``, each claim with an ``update``), its
        values re-read from the project's current sources. Where it has a
        claim whose shipped copy is intact, it decides that claim's state
        and update (see :func:`_apply_live`), in place of *report* and of
        the ``project_source`` hash check.

    Returns
    -------
    dict
        ``{"schema", "checked_at", "digest", "chain", "counts", "updates",
        "claims": [...]}``. ``chain`` is ``"broken"`` when any claim is not
        ``verified`` or ``unchecked``. Claims known not to stand in this version
        of the paper (``in_text`` false) are listed but not counted, and break
        the chain only when a claim in the text rests on them
        (``concerns_paper``). ``digest`` changes exactly when a
        claim's state, hashes or update change (``checked_at`` excluded), so
        a polling reader re-draws only on a change.
    """
    bundle_root = Path(bundle.root)
    project = Path(project_root) if project_root is not None else None
    if project is not None and project.resolve() == bundle_root.resolve():
        project = None
    reported = _report_states(report)
    live_states = _report_states(live)
    shipped = _shipped(getattr(bundle, "provenance", None))
    with ResourceReader(bundle_root) as bundle_reader:
        if project is None:
            claims = [_check_one(c, [bundle_reader], None, reported, shipped, live_states)
                      for c in bundle.claims]
        else:
            with ResourceReader(project) as project_reader:
                claims = [
                    _check_one(c, [bundle_reader, project_reader], project_reader,
                               reported, shipped, live_states)
                    for c in bundle.claims
                ]
    concerned = _concerning_the_paper(bundle.claims)
    for claim, record in zip(bundle.claims, claims):
        record["in_text"] = claim.in_text
        record["concerns_paper"] = claim.claim_id in concerned
    counts = {state: 0 for state in STATES}
    for claim in claims:
        if claim["in_text"] is not False:
            counts[claim["status"]] += 1
    of_the_paper = [c for c in claims if c["concerns_paper"]]
    broken = any(c["status"] in _BROKEN for c in of_the_paper)
    updates = sum(1 for c in of_the_paper if c.get("update", {}).get("state") == "changed")
    digest = hashlib.sha256(
        json.dumps(claims, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()
    return {
        "schema": LIVE_STATUS_SCHEMA,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "digest": digest,
        "chain": "broken" if broken else "intact",
        "counts": counts,
        "updates": updates,
        # When the provider last re-read the values (its live report), if it did.
        "values_checked_at": live.get("checked_at") if isinstance(live, Mapping) else None,
        "claims": claims,
    }
