"""Portable provider citation verdicts bound to the PDF they describe.

``citation-verification.json`` (schema ``scitex-live-paper/citation-verification/v1``,
JSON Schema shipped as ``citation-verification.schema.json``)::

    {"schema": "scitex-live-paper/citation-verification/v1",
     "pdf_sha256": "<hex of the bundled manuscript.pdf>",
     "citations": {"<bibtex key>": {"status": "verified", ...}},
     "checker": {"name": "scitex-scholar", "state": "checked", ...}}

Each verdict has a ``status`` (:data:`CITATION_STATES`) and optional detail
strings (:data:`DETAIL_FIELDS`; ``match`` says how the verdict was reached,
:data:`CITATION_MATCHES`). The optional top-level ``checker`` says which tool
produced the verdicts and whether it ran (:data:`CHECKER_STATES`): a build
that could not check its citations writes ``"state": "unchecked"`` and every
verdict ``"status": "unknown"``, so the file says so instead of being absent.
All optional fields were added within v1; readers that do not know them
ignore them.
"""

from hashlib import sha256
from pathlib import Path

CITATION_REPORT = "citation-verification.json"
CITATION_SCHEMA = "scitex-live-paper/citation-verification/v1"
#: ``exception``: a reference an author vouches for by hand (no lookup finds
#: it), shown with its reason -- the author's word, never "verified".
CITATION_STATES = frozenset({"verified", "stub", "unverified", "unknown", "exception"})
#: How a verdict was reached (optional ``match`` detail).
CITATION_MATCHES = frozenset(
    {
        "doi",  # a DOI resolved and its record matches the entry
        "identifier",  # another identifier (arXiv, corpus id) resolved
        "metadata",  # title/authors/year match a record; no identifier confirms it
        "unresolved",  # the entry's identifier did not resolve
        "not_found",  # no matching record in any source
        "placeholder",  # an auto-generated stub entry
        "not_in_bib",  # cited, but absent from the compiled bibliography
        "unchecked",  # no check ran for this key
        "manual",  # vouched for by hand (status "exception"): the bib entry says how
    }
)
#: Whether the citation checker ran (optional top-level ``checker.state``).
CHECKER_STATES = frozenset({"checked", "unchecked"})
DETAIL_FIELDS = (
    "doi",
    "source_id",
    "link",
    "reason",
    "resolver_source",
    "provenance",
    "claim_id",
)


def citation_verification(pdf: Path, citations: dict) -> dict:
    """Bind the per-key output of provider citation verification to a compiled PDF.

    Entries can also carry the matching Scholar provider, provenance, and
    an evidence claim ID. These fields are supplied by the tracing workflow.
    """
    with Path(pdf).open("rb") as stream:
        digest = stream_sha256(stream)
    return {
        "schema": CITATION_SCHEMA,
        "pdf_sha256": digest,
        "citations": citation_entries(citations),
    }


def citation_entries(entries: object) -> dict:
    return (
        {
            key: {
                "status": entry["status"],
                **{
                    field: entry[field]
                    for field in DETAIL_FIELDS
                    if isinstance(entry.get(field), str) and entry[field]
                },
            }
            for key, entry in entries.items()
            if isinstance(key, str)
            and key
            and isinstance(entry, dict)
            and isinstance(entry.get("status"), str)
            and entry["status"] in CITATION_STATES
        }
        if isinstance(entries, dict)
        else {}
    )


def citation_report_issues(report: object, pdf_sha256: str | None) -> list[str]:
    """Contract violations in a parsed ``citation-verification.json``.

    *pdf_sha256* is the bundled PDF's digest (``None`` skips the binding
    check). An empty list means a reader applies every verdict in it.
    """
    if not isinstance(report, dict):
        return ["top level must be a JSON object"]
    issues = []
    if report.get("schema") != CITATION_SCHEMA:
        issues.append(
            f"schema must be {CITATION_SCHEMA!r}, got {report.get('schema')!r}"
        )
    if pdf_sha256 is not None and report.get("pdf_sha256") != pdf_sha256:
        issues.append("pdf_sha256 does not match manuscript.pdf (verdicts are ignored)")
    citations = report.get("citations")
    if not isinstance(citations, dict):
        return [*issues, "citations must be an object keyed by BibTeX key"]
    for key, entry in citations.items():
        status = entry.get("status") if isinstance(entry, dict) else None
        if status not in CITATION_STATES:
            issues.append(
                f"citation {key!r}: status {status!r} is not one of {sorted(CITATION_STATES)}"
            )
            continue
        match = entry.get("match")
        if match is not None and match not in CITATION_MATCHES:
            issues.append(
                f"citation {key!r}: match {match!r} is not one of {sorted(CITATION_MATCHES)}"
            )
    checker = report.get("checker")
    if checker is not None:
        state = checker.get("state") if isinstance(checker, dict) else None
        if state not in CHECKER_STATES:
            issues.append(
                f"checker.state {state!r} is not one of {sorted(CHECKER_STATES)}"
            )
        elif state == "unchecked" and any(
            isinstance(e, dict) and e.get("status") != "unknown"
            for e in citations.values()
        ):
            issues.append(
                "checker.state is 'unchecked' but a verdict other than 'unknown' is present"
            )
    return issues


def stream_sha256(stream):
    digest = sha256()
    for chunk in iter(lambda: stream.read(131_072), b""):
        digest.update(chunk)
    return digest.hexdigest()
