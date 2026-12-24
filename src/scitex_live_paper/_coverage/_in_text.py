r"""Does a registered claim stand in this version of the paper?

A claim registry keeps every claim a project registered, also those whose place
in the text the author has since removed. ``claims.json`` lists them all, with
the file and line they were *registered* at, so it cannot say whether a claim is
still printed. :func:`mark_in_text` answers that from the paper itself and sets
``Claim.in_text``:

``True``
    The claim has a place in a bundle PDF (its anchors file, in the manuscript or
    the supplement), or its mark stands in the LaTeX the paper was compiled from.
``False``
    The paper was read and the claim is not there.
``None``
    It could not be told. A reader says so and claims neither.

Two readings are used, each only for what it can show:

* **the anchors file** of a compile that records positions (scitex-writer's
  schema, and at least one recorded number or not-a-claim region). It lists every
  printed number (``\vclaim``, ``\clewval``), so a value or statistic missing from
  it is not printed in that PDF. It does not list tables, and a sentence or a
  figure can be printed without a record, so for those a gap shows nothing.
* **the compiled LaTeX** scitex-writer keeps beside the PDF, one file with every
  part in it (``01_manuscript/manuscript.tex``, ``02_supplementary/supplementary.tex``),
  when the host names the project. It shows all kinds.

A claim registered in the supplement of a paper that is shown without one is not
called absent unless the supplement's own text was read.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .._pdf_anchors import _read_sidecar, _valid_anchor

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from ..bundle import Claim

__all__ = ["MAX_TEXT_BYTES", "claims_in_text", "mark_in_text", "marks_in_tex"]

#: Largest compiled LaTeX file read (a long paper with every part in it is ~1 MB).
MAX_TEXT_BYTES = 16 * 1_024 * 1_024

_WRITER_SCHEMA = "scitex-writer.pdf-anchors/"
#: Each document's folder in a scitex-writer project, and its compiled LaTeX.
_WRITER_TEX = {
    "manuscript": ("01_manuscript", "manuscript.tex"),
    "supplementary": ("02_supplementary", "supplementary.tex"),
}
_ANCHOR_KEYS = {"manuscript": "anchor", "supplementary": "supplementary_anchor"}
#: Kinds the anchors file lists completely.
_PRINTED_NUMBERS = frozenset({"value", "statistic"})

_COMMENT = re.compile(r"(?<!\\)%.*")
#: ``\command[options]{name}``: the first argument of any command.
_COMMAND = re.compile(r"\\([A-Za-z@]+)\*?\s*(?:\[[^\[\]]*\]\s*)?\{\s*([^{}\\\s,]+)\s*\}")
_LABEL_IN_VALUE = re.compile(r"\\(?:ref|label)\{([^{}]+)\}")
#: Commands that point at a thing printed elsewhere, or do not print at all.
_POINTERS = re.compile(
    r"(?:[a-zA-Z]*ref|hyperlink|[a-zA-Z]*cite[a-zA-Z]*|input|include|begin|end|"
    r"endcsname|includegraphics|bibitem|detokenize)$"
)


def marks_in_tex(tex: str) -> set[str]:
    """Names marked in the body of a LaTeX document: claim ids and labels.

    The first argument of each command that prints or labels something
    (``\\vclaim{id}``, ``\\sclaim{id}{..}{..}``, ``\\label{tab:x}``); comments
    and commands that only refer to a name are left out. Of the preamble only
    claim marks are read: ``\\newcommand{\\n}{\\vclaim{id}}`` prints the claim
    wherever ``\\n`` stands, so such a claim cannot be called absent.
    """
    preamble, begins, body = _COMMENT.sub("", tex).partition("\\begin{document}")
    if not begins:
        preamble, body = "", preamble
    return {
        name for command, name in _COMMAND.findall(body) if not _POINTERS.match(command)
    } | {
        name
        for command, name in _COMMAND.findall(preamble)
        if command in {"vclaim", "sclaim", "clewval"}
    }


def claims_in_text(claims: Iterable[Claim]) -> list[Claim]:
    """The claims to count for this paper: all but those known not to be in it."""
    return [claim for claim in claims if claim.in_text is not False]


def mark_in_text(
    claims: list[Claim],
    sidecars: dict[str, Path | None],
    *,
    project: str | Path | None = None,
    manuscript_tex: str | None = None,
) -> None:
    """Set ``in_text`` on each of *claims* (see the module docstring).

    *sidecars* holds, for each document whose PDF the bundle carries, the anchors
    file that was applied to the claims (``None`` when there was none).
    *project* is the project folder the host authorized, and *manuscript_tex* the
    text of a LaTeX manuscript.
    """
    waiting = []
    for claim in claims:
        if any(_valid_anchor(claim.extras.get(key)) for key in _ANCHOR_KEYS.values()):
            claim.in_text = True
        else:
            waiting.append(claim)
    if not waiting:
        return
    marks: dict[str, set[str]] = {}
    if project is not None:
        marks = _compiled_marks(Path(project), _writer_roots(claims))
    # A LaTeX manuscript may place claims by file and line only, so what it does
    # not mark stays unknown.
    own = marks_in_tex(manuscript_tex) if manuscript_tex else set()
    recorded = {name for name, path in sidecars.items() if _records_numbers(path)}
    for claim in waiting:
        names = _names(claim)
        if names & own or any(names & found for found in marks.values()):
            claim.in_text = True
        elif all(
            document in marks
            or (claim.claim_type in _PRINTED_NUMBERS and document in recorded)
            for document in _documents_to_read(claim, sidecars)
        ):
            claim.in_text = False


def _names(claim: Claim) -> set[str]:
    """What marks *claim* in LaTeX: its id, and the label its value refers to."""
    label = _LABEL_IN_VALUE.search(claim.claim_value or "")
    return {claim.claim_id, *([label[1].strip()] if label else [])}


def _documents_to_read(claim: Claim, sidecars: dict[str, Any]) -> set[str]:
    """The documents that must be read before *claim* can be called absent."""
    folder = _WRITER_TEX["supplementary"][0]
    registered = folder in Path(claim.file_path).parts
    return {"manuscript", *sidecars, *(["supplementary"] if registered else [])}


def _records_numbers(sidecar: Path | None) -> bool:
    """Whether this compile recorded where its numbers are printed."""
    payload = _read_sidecar(sidecar) if sidecar is not None else None
    if not isinstance(payload, dict):
        return False
    if not str(payload.get("schema") or "").startswith(_WRITER_SCHEMA):
        return False
    marked = [
        anchor
        for anchor in (payload.get("anchors") or {}).values()
        if isinstance(anchor, dict) and anchor.get("kind", "claim") == "claim"
    ]
    return bool(marked or payload.get("noclaim"))


def _writer_roots(claims: list[Claim]) -> set[Path]:
    """The project's scitex-writer folders, from where its claims are registered."""
    folders = {folder for folder, _name in _WRITER_TEX.values()}
    roots = set()
    for claim in claims:
        path = Path(claim.file_path)
        if path.is_absolute():
            continue
        for at, part in enumerate(path.parts):
            if part in folders:
                roots.add(Path(*path.parts[:at]))
                break
    return roots


def _compiled_marks(project: Path, roots: set[Path]) -> dict[str, set[str]]:
    """``{document: names marked in its compiled LaTeX}`` for the readable files.

    A document is left out when its file is absent, a link, too large or in no
    known place: its claims then stay unknown, which the reader says.
    """
    from .._django._evidence_files import ResourceError, ResourceReader

    if len(roots) != 1:
        return {}
    (root,) = roots
    found = {}
    try:
        with ResourceReader(project.resolve()) as reader:
            for document, (folder, name) in _WRITER_TEX.items():
                try:
                    raw = reader.read(root / folder / name, limit=MAX_TEXT_BYTES)
                except ResourceError:
                    continue
                found[document] = marks_in_tex(raw.decode("utf-8", errors="replace"))
    except ResourceError:
        return {}
    return found
