"""Load PDF-bound citation evidence from the request's authorized bundle.

Each bundle PDF has its own report, bound to its bytes by ``pdf_sha256``: the
manuscript's ``manuscript.pdf-citation-verification.json`` (else the legacy
``citation-verification.json``) and, with a supplement,
``supplementary.pdf-citation-verification.json``. With a supplement the
verdicts are merged per BibTeX key (:func:`merge_citation_entries`), so a
reference cited in both documents is one citation.
"""

import json

from scitex_live_paper.evidence.citations import (
    CITATION_SCHEMA,
    citation_entries,
    citation_report_names,
    merge_citation_entries,
    stream_sha256,
)

from .._evidence_files import ResourceError, ResourceReader


def _document_verdicts(bundle, doc_type):
    """The verdicts of *doc_type*'s first usable report, else ``{}``."""
    pdf = (
        bundle.manuscript_path
        if doc_type == "manuscript"
        else getattr(bundle, "supplementary_path", None)
    )
    if pdf is None or pdf.suffix.lower() != ".pdf":
        return {}
    names = citation_report_names(pdf.name, legacy=doc_type == "manuscript")
    digest = None
    try:
        with ResourceReader(bundle.root) as reader:
            for name in names:
                try:
                    report = json.loads(reader.read(name, limit=1_048_576))
                except (ResourceError, OSError, ValueError):
                    continue
                if (
                    not isinstance(report, dict)
                    or report.get("schema") != CITATION_SCHEMA
                ):
                    continue
                if digest is None:
                    with reader.open_regular_file(pdf) as stream:
                        digest = stream_sha256(stream)
                if digest != report.get("pdf_sha256"):
                    continue
                return citation_entries(report.get("citations"))
    except (ResourceError, OSError, ValueError):
        return {}
    return {}


def read_citation_verification(bundle):
    """``{cite_key: verdict}`` for the bundle's PDFs (merged with a supplement)."""
    manuscript = _document_verdicts(bundle, "manuscript")
    if getattr(bundle, "supplementary_path", None) is None:
        return manuscript
    return merge_citation_entries(
        {
            "manuscript": manuscript,
            "supplementary": _document_verdicts(bundle, "supplementary"),
        }
    )
