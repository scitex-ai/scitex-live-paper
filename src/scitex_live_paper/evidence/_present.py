"""The ONE present state of every number, from the files on its whole path.

The report says which files a claim rests on: every script, input and output
of its graph, with the hash of the record. :func:`present_states` reads them
again (:mod:`._file_state`) and says, per claim, what holds now:

``unchanged``
    Every file on the path was read and is the recorded one.
``changed``
    At least one was read and differs.
``mismatch`` / ``rests_on_mismatch``
    The files hold, but the provider now reads another value at the source;
    or the claim rests on such a number.
``checking``
    The files are still being read. Ask again.
``as_recorded``
    The files do not travel with this copy of the paper and there is no
    project here, the record says that they lay outside the project, or the
    author names them as not published (:mod:`._not_published`): what the
    record said on its day (``as_of``), and no more.
``not_checked``
    One of the files could not be checked, or the path is not known
    (``reason``). Never green by absence.

``group`` is the state's colour in every view: the four of the Key
(``verified``, ``suspect``, ``failed``, ``exception``), ``changed``, and the
neutral ``checking``, ``recorded`` and ``unchecked``. The browser shows it and
computes none of it.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable, Mapping
from pathlib import PurePosixPath
from typing import Any

from ._file_state import (
    CHANGED,
    CHECKING,
    NOT_CHECKED,
    UNCHANGED,
    FileRef,
    usable_hash,
)
from ._present_words import present_words
from ._states import NOT_SUPPORTED

__all__ = [
    "claim_paths",
    "path_files",
    "file_key",
    "node_file_ref",
    "present_before",
    "present_states",
    "stored_group",
]

GROUPS = ("verified", "suspect", "failed", "exception")
#: Files listed with a claim; a sentence says how many more there are.
_MAX_LISTED = 6

_RANK = {None: -1, UNCHANGED: 0, NOT_CHECKED: 1, CHECKING: 2, CHANGED: 3}


# -- the path ----------------------------------------------------------------
def _nodes(
    graph: Mapping[str, Any], shared: Mapping[str, Any]
) -> list[Mapping[str, Any]]:
    """The graph's nodes, a shared graph's (``ref``) with the claim's own over it."""
    own = [n for n in graph.get("nodes") or [] if isinstance(n, Mapping)]
    base = shared.get(graph["ref"]) if isinstance(graph.get("ref"), str) else None
    if not isinstance(base, Mapping):
        return own
    replaced = {n.get("id"): n for n in own}
    nodes = [
        replaced.pop(n.get("id"), n)
        for n in base.get("nodes") or []
        if isinstance(n, Mapping)
    ]
    return nodes + [n for n in own if n.get("id") in replaced]


def _sources(graph: Mapping[str, Any], shared: Mapping[str, Any]) -> set:
    """The ids of the nodes another node of the graph rests on."""
    base = shared.get(graph["ref"]) if isinstance(graph.get("ref"), str) else None
    parts = [graph, base] if isinstance(base, Mapping) else [graph]
    return {
        edge.get("source")
        for part in parts
        for edge in part.get("edges") or []
        if isinstance(edge, Mapping)
    }


def _step(node: Mapping[str, Any]) -> bool:
    """Is this a process that names no program at all? There is no file to read; it is said."""
    return node.get("kind") == "process" and "script" not in node


def node_file_ref(node: Mapping[str, Any]) -> FileRef | None:
    """The file a graph node stands for; None for a node that is no file.

    A process without the field ``script`` is a step of a program that keeps no
    script (:func:`_step`); one whose ``script`` names no file is a run whose
    script is not known, and that is never green.
    """
    kind = node.get("kind")
    external = node.get("external") is True
    if _step(node):
        return None
    if kind == "process":
        script = node.get("script") if isinstance(node.get("script"), Mapping) else {}
        # A run whose script is not recorded: named by the run, never checked.
        return FileRef(
            script.get("file") or str(node.get("label") or "?"),
            script.get("hash") if script.get("file") else None,
            "script",
            external,
        )
    if kind in ("input", "output") or (kind == "other" and node.get("hash")):
        return FileRef(
            str(node.get("label") or "?"),
            node.get("hash"),
            "output" if kind == "output" else "input",
            external,
        )
    return None


def file_key(node: Mapping[str, Any]) -> str | None:
    """The key of a graph node's file in ``live-status`` ``files``; None for no file."""
    ref = node_file_ref(node)
    return ref and ref.key


#: Paths read from a report, kept with it: a large report names tens of thousands.
_PATHS: OrderedDict[int, tuple[Any, dict]] = OrderedDict()


def claim_paths(report: Any) -> dict[str, tuple[tuple[FileRef, ...], tuple[str, ...], frozenset]]:
    """``{claim_id: (files, names of the claims it rests on, steps that name no program)}``."""
    if not isinstance(report, Mapping):
        return {}
    known = _PATHS.get(id(report))
    if known is not None and known[0] is report:
        return known[1]
    shared = report.get("graphs") if isinstance(report.get("graphs"), Mapping) else {}
    found: dict[str, tuple[tuple[FileRef, ...], tuple[str, ...], frozenset]] = {}
    for claim in report.get("claims") or ():
        if not isinstance(claim, Mapping) or not isinstance(claim.get("claim_id"), str):
            continue
        graph = claim.get("graph")
        nodes = _nodes(graph, shared) if isinstance(graph, Mapping) else []
        files = dict.fromkeys(
            ref for node in nodes if (ref := node_file_ref(node)) is not None
        )
        # The claim's own node supports nothing: the others are what it rests on.
        held = _sources(graph, shared) if isinstance(graph, Mapping) else set()
        rests = dict.fromkeys(
            node["label"]
            for node in nodes
            if node.get("kind") == "claim"
            and node.get("id") in held
            and isinstance(node.get("label"), str)
        )
        steps = frozenset(str(node.get("label") or node.get("id")) for node in nodes if _step(node))
        found[claim["claim_id"]] = (tuple(files), tuple(rests), steps)
    _PATHS[id(report)] = (report, found)
    while len(_PATHS) > 4:
        _PATHS.popitem(last=False)
    return found


# -- what the paper was made with --------------------------------------------
def _meaning(status: Any) -> str:
    if status in ("verified", "frozen"):
        return "verified"
    if status in ("mismatch", "missing", "failed"):
        return "failed"
    return "exception" if status == "exception" else "suspect"


def stored_group(claim, display_groups: Mapping[str, str] | None = None) -> str:
    """The Key state the paper was made with: the registry's own, else its status map, else ours."""
    own = claim.extras.get("display_group")
    if own in GROUPS:
        return own
    mapped = (display_groups or {}).get(claim.status)
    return mapped if mapped in GROUPS else _meaning(claim.status)


def _stored(claim, entry: Mapping[str, Any], display_groups) -> str:
    """:func:`stored_group`, corrected by the provider's record, never upwards.

    ``failed`` where it says the value does not hold; ``exception`` where a step
    behind it was declared by hand, also when the registry alone says verified.
    """
    if entry.get("state") == NOT_SUPPORTED:
        return "failed"
    stored = stored_group(claim, display_groups)
    return "exception" if stored == "verified" and entry.get("declared_exception") else stored


def _never_checked(claim) -> bool:
    status = claim.extras.get("resolved_status") or claim.status
    return not status or status == "registered"


def _day(*candidates: Any) -> str | None:
    """The first date given, as ``YYYY-MM-DD``."""
    for value in candidates:
        text = str(value or "").strip()
        if len(text) >= 10 and text[:4].isdigit() and text[4] == "-":
            return text[:10]
    return None


def _as_of(claim, entry: Mapping[str, Any], report: Any) -> str | None:
    block = (
        entry.get("verification")
        if isinstance(entry.get("verification"), Mapping)
        else {}
    )
    said = report if isinstance(report, Mapping) else {}
    return _day(
        said.get("checked_at"),
        block.get("checked_at"),
        block.get("verified_at"),
        claim.verified_at,  # not registered_at: that day the number was named, not checked
    )


def present_before(
    claim, display_groups: Mapping[str, str] | None = None
) -> dict[str, Any]:
    """A claim's state before anything was read again: never green."""
    stored = stored_group(claim, display_groups)
    present = {
        "state": CHECKING,
        "group": CHECKING if stored == "verified" else stored,
        "files": [],
        "as_of": _as_of(claim, {}, None),
    }
    return {**present, "say": present_words(present, claim.claim_type)}


# -- the present ---------------------------------------------------------------
def _own_files(claim, path) -> tuple[list[FileRef], str | None]:
    """The files of the claim's own path, and why the path as a whole cannot be trusted."""
    files = path[0] if path is not None else ()
    out = list(files)
    named = {ref.path: ref for ref in files}
    extra = claim.extras.get("project_source")
    outdated = None
    for name in (claim.source_file, extra):
        ref = named.get(name)
        if ref and usable_hash(ref.recorded) and usable_hash(claim.source_hash):
            a, b = usable_hash(ref.recorded), usable_hash(claim.source_hash)
            if not (a.startswith(b) or b.startswith(a)):
                outdated = "outdated"
    if isinstance(claim.source_file, str) and claim.source_file.strip():
        # The cited file with the hash the paper itself keeps.
        ref = named.get(claim.source_file)
        cited = FileRef(
            claim.source_file,
            claim.source_hash or (ref and ref.recorded),
            "cited",
            bool(ref and ref.external),
        )
        # A record of another version says nothing of this one's path.
        out = ([] if outdated else [f for f in out if f.key != cited.key]) + [cited]
    return out, outdated


def path_files(claims: Iterable[Any], report: Any) -> list[FileRef]:
    """Every file on the path of any of *claims*."""
    paths = claim_paths(report)
    return list(dict.fromkeys(ref for claim in claims for ref in _own_files(claim, paths.get(claim.claim_id))[0]))


def present_states(
    claims: Iterable[Any],
    report: Any,
    results: Mapping[str, Mapping[str, Any]],
    checker,
    display_groups: Mapping[str, str] | None = None,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """``({claim_id: present}, {file key: file state})``.

    *results* is what :func:`~.live_check.check_claims` found of each claim's
    own cited file and value; *checker* a :class:`~._file_state.FileChecker`.
    """
    claims = list(claims)
    paths = claim_paths(report)
    entries = {
        e["claim_id"]: e
        for e in (report.get("claims") or () if isinstance(report, Mapping) else ())
        if isinstance(e, Mapping) and isinstance(e.get("claim_id"), str)
    }
    ids = {claim.claim_id for claim in claims}
    own: dict[str, list[FileRef]] = {}
    whole: dict[str, str | None] = {}
    rests: dict[str, list[str]] = {}
    for claim in claims:
        path = paths.get(claim.claim_id)
        own[claim.claim_id], whole[claim.claim_id] = _own_files(claim, path)
        said = claim.extras.get("supports")
        names = [*(path[1] if path else ()), *(said if isinstance(said, list) else ())]
        # A citation is no file; a pinned file ("file:") stands in the graph with its hash.
        rests[claim.claim_id] = [
            n
            for n in dict.fromkeys(names)
            if isinstance(n, str)
            and n != claim.claim_id
            and not n.startswith(("cite:", "file:"))
        ]
        if path is None:
            whole[claim.claim_id] = "no_report"
        elif not path[0] and not path[1]:
            whole[claim.claim_id] = "no_path"
    files = checker.states(ref for refs in own.values() for ref in refs)

    # Each claim's own findings, then what comes to it through the claims it rests on.
    found: dict[str, dict[str, Any]] = {}
    for claim in claims:
        name = claim.claim_id
        listed = {ref.key: files[ref.key] for ref in own[name]}
        state = max((f["state"] for f in listed.values()), key=_RANK.get, default=None)
        reasons = {f["reason"] for f in listed.values() if "reason" in f}
        status = results.get(name, {}).get("status")
        if status == "source_changed":
            state = CHANGED
        elif status == "source_missing":
            reasons.add("missing")
        if entries.get(name, {}).get("guest_withheld") is True:
            reasons.add("not_published")
        if whole[name]:
            reasons.add(whole[name])
        if any(n not in ids for n in rests[name]):
            reasons.add("no_path")
        if reasons and _RANK[state] < _RANK[NOT_CHECKED]:
            state = NOT_CHECKED
        found[name] = {
            "state": state,
            "files": listed,
            "reasons": reasons,
            "steps": paths[name][2] if name in paths else frozenset(),
            "mismatch": status == "value_mismatch",
            "via": False,
        }
    moved = True
    while moved:  # each round only adds, so a circle of claims ends too
        moved = False
        for name, mine in found.items():
            for other in rests[name]:
                theirs = found.get(other)
                if theirs is None or theirs["state"] is None:
                    continue
                broken = theirs["mismatch"] or theirs["via"]
                if (
                    _RANK[theirs["state"]] > _RANK[mine["state"]]
                    or not theirs["files"].keys() <= mine["files"].keys()
                    or not theirs["reasons"] <= mine["reasons"]
                    or not theirs["steps"] <= mine["steps"]
                    or (broken and not mine["via"])
                ):
                    mine["state"] = max(mine["state"], theirs["state"], key=_RANK.get)
                    mine["files"] = {**mine["files"], **theirs["files"]}
                    mine["reasons"] = mine["reasons"] | theirs["reasons"]
                    mine["steps"] = mine["steps"] | theirs["steps"]
                    mine["via"] = mine["via"] or broken
                    moved = True
    present = {
        claim.claim_id: _present(
            claim,
            found[claim.claim_id],
            results.get(claim.claim_id, {}),
            entries.get(claim.claim_id, {}),
            report,
            display_groups,
        )
        for claim in claims
    }
    return present, files


_REASON_ORDER = (
    "outdated",
    "no_report",
    "no_path",
    "missing",
    "unreadable",
    "too_large",
    "outside",
    "no_hash",
    "external",
    "not_included",
    "not_published",
)


def _present(claim, mine, result, entry, report, display_groups) -> dict[str, Any]:
    state, reasons = mine["state"], mine["reasons"]
    if state is None:
        state, reasons = NOT_CHECKED, reasons | {"no_path"}
    reason = None
    if state == NOT_CHECKED:
        reason = next((r for r in _REASON_ORDER if r in reasons), "no_path")
        # Files out of reach here, as the record knew: its own day, and no more.
        if reasons <= {"not_included", "not_published", "external"}:
            state = "as_recorded"
    elif state == UNCHANGED and mine["mismatch"]:
        state = "mismatch"
    elif state == UNCHANGED and mine["via"]:
        state = "rests_on_mismatch"
    listed = [f for f in mine["files"].values() if f["state"] != UNCHANGED]
    listed.sort(key=lambda f: (-_RANK[f["state"]], str(f["path"])))
    present: dict[str, Any] = {
        "state": state,
        "group": _group(
            claim, state, result, _stored(claim, entry, display_groups)
        ),
        "file_count": len(mine["files"]),
        "step_count": len(mine["steps"]),
        "files": [
            {k: f[k] for k in ("path", "role", "state", "reason", "why") if k in f}
            for f in listed[:_MAX_LISTED]
        ],
        "as_of": _as_of(claim, entry, report),
    }
    if reason:
        present["reason"] = reason
    if "not_published" in reasons:
        present["not_published"] = True
    if (
        state == "as_recorded"
        and (result.get("status"), result.get("checked")) == ("verified", "value")
        and isinstance(claim.source_file, str)
    ):
        # The file it cites is here and agrees; what lies behind that file is not.
        present["held_in"] = PurePosixPath(claim.source_file).name
    return {
        **present,
        "say": present_words({**present, "files": listed}, claim.claim_type),
    }


def _group(claim, state: str, result: Mapping[str, Any], stored: str) -> str:
    """The colour of the state. What was found when the paper was made is not undone by a check."""
    if stored == "failed" or state == "mismatch":
        return "failed"
    if state == CHANGED:
        return "changed"
    if stored == "exception":
        return "exception"
    if state == "rests_on_mismatch":
        return "suspect"
    # Only registered so far: a check that compared the number decides.
    compared = "value" in (result.get("checked"), result.get("reported"))
    if stored != "verified" and not (_never_checked(claim) and compared):
        return "suspect"
    if state in (CHECKING, "as_recorded", NOT_CHECKED):
        return {
            CHECKING: CHECKING,
            "as_recorded": "recorded",
            NOT_CHECKED: "unchecked",
        }[state]
    # The files hold, but the provider could not compare the number.
    unsettled = (
        result.get("status") == "unchecked"
        and result.get("cited_hash")
        and not result.get("checked")
    )
    return "suspect" if unsettled else "verified"
