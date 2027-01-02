"""Bundle loader for `scitex-live-paper`.

Reads an accepted manuscript bundle directory laid out as:

    bundle/
      manuscript.pdf     (or .tex)
      claims.json        # schema OWNED upstream by the claim registry (read-only here)
      dag.mmd            # mermaid source string (from the claim registry)
      dag-navigation.json # OPTIONAL viewer metadata for Mermaid node IDs
      figz/              # figure blobs (figz / pltz)
      provenance.yaml    # hash-linked artefacts
      manuscript.pdf-anchors.json  # OPTIONAL claim positions written by
                         # scitex-writer (legacy name: pdf-anchors.json);
                         # applied when its pdf_sha256 matches
                         # manuscript.pdf (see _pdf_anchors)
      supplementary.pdf  # OPTIONAL supplementary material, with its own
      supplementary.pdf-anchors.json  # claim positions and
      supplementary.pdf-citation-verification.json  # citation verdicts
                         # (scitex-writer's names; no legacy names)
      state.yaml         # OPTIONAL render-time lifecycle metadata
                         # (preprint / accepted / published, journal,
                         # DOI, pinned re-verify commit). Absent →
                         # defaults to ``PaperState(stage="preprint")``.
      self-proof.json    # OPTIONAL reproduction receipt from the paper
                         # project's ``make self-proof`` (every claim
                         # re-derived from a fresh clone). Absent or
                         # malformed → ``Bundle.self_proof is None``
                         # (see :mod:`scitex_live_paper._self_proof`).

Boundary
--------
`scitex-live-paper` is a **thin consumer** of the claim model. We mirror
the fields we need to *render* — id / type / status / hash / source link
— and stash everything else under ``Claim.extras`` so forward-compatible
fields added by the claim registry that produced claims.json flow through untouched.

The ``state.yaml`` convention is owned by **this** package (render-time
metadata — header label, re-verify pin) and does not extend or modify
the upstream claim / DAG schemas. Hosts can override at render/mount
time via :class:`scitex_live_paper.BundleContext`; the value here is
the bundle's own default.

If a feature requires a new claim field, **open the upstream issue against
the claim registry that produces claims.json** — never invent fields here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from ._bundle_state import _load_paper_state, _states_lifecycle  # re-exported
from ._documents import (
    DOCUMENT_TYPES,
    SUPPLEMENTARY_ANCHOR,
    SUPPLEMENTARY_FILENAME,
    _anchored_claim_ids,
    _apply_pdf_anchors,
    _apply_supplementary_anchors,
    _load_dag_navigation,
    _resolve_supplementary,
)
from ._files._project_access import (
    checks_project_files,
    manuscript_unavailable,
    may_read_bundle_member,
)
from ._files._members import LOCAL_FILES, MemberFiles, member_files
from ._coverage._in_text import mark_in_text
from ._self_proof import SELF_PROOF_FILENAME, SelfProof, load_self_proof
from .project_bundle import DAG_NAVIGATION_FILENAME

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from ._types import PaperState

__all__ = [
    "DOCUMENT_TYPES",
    "SUPPLEMENTARY_ANCHOR",
    "SUPPLEMENTARY_FILENAME",
    "Bundle",
    "BundleError",
    "BundleMissingError",
    "BundleOutsideProjectError",
    "Claim",
    "SelfProof",
    "load",
]

def _default_paper_state() -> PaperState:
    """Return :class:`PaperState` default (``stage="preprint"``).

    Lazy import so :mod:`bundle` stays importable without forcing
    :mod:`._types` first (the two re-export through ``__init__``).
    """
    from ._types import PaperState

    return PaperState()


class BundleError(ValueError):
    """Raised when a bundle directory is malformed or missing a required file."""


class BundleMissingError(BundleError):
    """A bundle directory or required manuscript/claims member is absent.

    Remains a BundleError for existing library callers. Hosts can classify
    expected absence separately from malformed data without parsing messages.
    """


class BundleOutsideProjectError(BundleError):
    """In a host: the bundle, or a file of it, is not a file of the project."""


# Fields we deserialise into typed slots. Anything else in the
# upstream claim record flows through into ``Claim.extras`` so future schema
# additions do not break the renderer.
_CLAIM_TYPED_FIELDS = frozenset(
    {
        "claim_id",
        "file_path",
        "line_number",
        "claim_type",
        "claim_value",
        "source_session",
        "source_file",
        "source_hash",
        "registered_at",
        "verified_at",
        "status",
    }
)


@dataclass
class Claim:
    """A traceable assertion, mirrored from a ``claims.json`` record.

    This dataclass **mirrors** the upstream shape; it does not define or
    extend it. Unknown fields are preserved in ``extras`` so an upstream
    schema bump does not require a release here.
    """

    claim_id: str
    file_path: str
    claim_type: str
    line_number: int | None = None
    claim_value: str | None = None
    source_session: str | None = None
    source_file: str | None = None
    source_hash: str | None = None
    registered_at: str | None = None
    verified_at: str | None = None
    status: str = "registered"
    extras: dict[str, Any] = field(default_factory=dict)
    #: Whether the claim stands in this version of the paper: read from the
    #: paper by :func:`load`, never from the record. ``None``: it could not be
    #: told (see :mod:`scitex_live_paper._coverage._in_text`).
    in_text: bool | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Claim:
        """Lenient deserialiser. Tolerates unknown keys (stashed in ``extras``).

        Raises
        ------
        BundleError
            If a required field (``claim_id`` / ``file_path`` /
            ``claim_type``) is missing.
        """
        if not isinstance(data, dict):
            raise BundleError(
                f"claim entry must be a mapping, got {type(data).__name__}"
            )
        for required in ("claim_id", "file_path", "claim_type"):
            if required not in data:
                raise BundleError(f"claim entry missing required field: {required!r}")
        typed = {k: v for k, v in data.items() if k in _CLAIM_TYPED_FIELDS}
        extras = {k: v for k, v in data.items() if k not in _CLAIM_TYPED_FIELDS}
        # claims.json status palette v1.3 renamed the claim status "partial" to
        # "suspect" — same semantic state (source verified, chain not).
        # The upstream registry normalizes legacy rows at read time; a
        # pre-v1.3 claims.json is a serialized snapshot, so we apply the
        # same normalization at ingest.
        if typed.get("status") == "partial":
            typed["status"] = "suspect"
        # claim_value is display text. A structured value (a multi-value
        # claim such as {"n": 51, "N": 51}) is shown the way a manuscript
        # states it ("51/51"), never as a Python or JSON repr.
        value = typed.get("claim_value")
        if value is not None and not isinstance(value, str):
            from scitex_live_paper._renderer._values import display_value

            typed["claim_value"] = display_value(value)
        return cls(**typed, extras=extras)

    @property
    def label(self) -> str:
        """Human-readable one-line label: what the number is, then its value.

        A scitex-writer claim stores the bare value in ``claim_value``
        (``"7"``) and what it means in ``metadata`` (``context``,
        ``value.display``, ``value.unit``; schema ``scitex-writer-claim/*``).
        A list of bare numbers is unreadable, so when that metadata is
        present the label is ``"<context>: <display> <unit>"``. Otherwise
        ``claim_value`` (then ``claim_id``) is used unchanged. Read-only:
        nothing is added to the claim.
        """
        meta = self.extras.get("metadata")
        if isinstance(meta, dict) and isinstance(meta.get("context"), str):
            value = meta.get("value") if isinstance(meta.get("value"), dict) else {}
            shown = value.get("display", self.claim_value)
            unit = value.get("unit") or ""
            if shown is not None and str(shown) != "":
                return f"{meta['context']}: {shown} {unit}".rstrip()
            return meta["context"]
        return self.claim_value or self.claim_id


@dataclass
class Bundle:
    """An accepted manuscript bundle, loaded into memory.

    Attributes
    ----------
    root
        Path to the bundle directory itself.
    claims
        Parsed claim list (from ``claims.json``). May be empty.
    dag
        Mermaid source string from ``dag.mmd`` (empty string if absent).
    provenance
        Parsed ``provenance.yaml`` (empty dict if absent).
    manuscript_path
        Path to ``manuscript.pdf`` or ``manuscript.tex`` (whichever exists).
    figz_dir
        Path to ``figz/`` (may not exist on disk; check before use).
    schema_version
        Optional ``"schema"`` value carried from ``claims.json`` (passes
        through for the renderer to display; this package does not
        validate the version).
    paper_state
        Render-time lifecycle metadata loaded from the bundle's
        optional ``state.yaml`` (see :func:`_load_paper_state`). Absent
        file → :class:`PaperState` default (``stage="preprint"``).
        Hosts can override at render/mount time via
        :class:`scitex_live_paper.BundleContext.paper_state`; the value
        here is the bundle's own default.
    pdf_anchors_path
        The PDF anchors sidecar whose anchors were applied to the claims
        (``manuscript.pdf-anchors.json`` or ``pdf-anchors.json``, see
        :mod:`scitex_live_paper._pdf_anchors`), else ``None``.
    pdf_anchors
        The validated ``{claim_id: {"page", "bbox"}}`` map read from that
        sidecar (empty when none was usable).
    pdf_noclaim
        Regions of the PDF the author marked as not claims
        (``[{"page", "bbox"}]`` from that sidecar's ``noclaim``); a coverage
        check never flags anything inside them.
    supplementary_path
        Path to the optional ``supplementary.pdf``, else ``None``.
    supplementary_anchors_path
        The supplement's anchors sidecar
        (``supplementary.pdf-anchors.json``) when usable, else ``None``.
    supplementary_anchors
        Its validated ``{claim_id: {"page", "bbox"}}`` map, applied to each
        claim as ``extras["supplementary_anchor"]``.
    supplementary_noclaim
        The supplement's not-a-claim regions.
    dag_navigation
        Optional Mermaid node kinds and links to anchored PDF claims.
    self_proof
        Optional reproduction receipt from ``self-proof.json``
        (:class:`SelfProof`). ``None`` when absent or malformed.
    """

    root: Path
    claims: list[Claim]
    dag: str
    provenance: dict[str, Any]
    manuscript_path: Path
    figz_dir: Path
    schema_version: str | None = None
    paper_state: PaperState = field(default_factory=_default_paper_state)
    #: The bundle states its lifecycle (a ``state.yaml``). Only a stated stage
    #: is shown to readers (the stage notice, the page watermark); an unstated
    #: one is the default above, which a reader is never told.
    stage_stated: bool = False
    pdf_anchors_path: Path | None = None
    pdf_anchors: dict[str, dict[str, Any]] = field(default_factory=dict)
    pdf_noclaim: list[dict[str, Any]] = field(default_factory=list)
    self_proof: SelfProof | None = None
    dag_navigation: dict[str, dict[str, str]] = field(default_factory=dict)
    supplementary_path: Path | None = None
    supplementary_anchors_path: Path | None = None
    supplementary_anchors: dict[str, dict[str, Any]] = field(default_factory=dict)
    supplementary_noclaim: list[dict[str, Any]] = field(default_factory=list)

    @property
    def documents(self) -> list[str]:
        """The PDFs this bundle carries, as ``doc_type`` names, in reading order."""
        pdf = self.manuscript_path.suffix.lower() == ".pdf"
        return [
            *(["manuscript"] if pdf else []),
            *(["supplementary"] if self.supplementary_path is not None else []),
        ]

    def document_path(self, doc_type: str) -> Path | None:
        """The PDF for *doc_type* (``manuscript`` / ``supplementary``), or ``None``."""
        if doc_type == "manuscript":
            return self.manuscript_path
        if doc_type == "supplementary":
            return self.supplementary_path
        return None

    def document_noclaim(self, doc_type: str) -> list[dict[str, Any]]:
        """The not-a-claim regions of *doc_type*'s PDF."""
        if doc_type == "supplementary":
            return self.supplementary_noclaim
        return self.pdf_noclaim if doc_type == "manuscript" else []

    def producing_script(self, claim: Claim) -> str | None:
        """The script that produced *claim*'s source file, if recorded.

        ``claim.source_file`` is the data file the value was read from (a
        script output or a config file), not the script. The producing
        script is recorded per session in ``provenance.yaml``
        (``sessions[<source_session>].script``); claims without a session
        (configuration constants) have none.
        """
        sessions = self.provenance.get("sessions")
        if not claim.source_session or not isinstance(sessions, dict):
            return None
        record = sessions.get(claim.source_session)
        if isinstance(record, dict) and isinstance(record.get("script"), str):
            return record["script"]
        return None


def _resolve_manuscript(root: Path, files: MemberFiles = LOCAL_FILES) -> Path:
    """Locate ``manuscript.pdf`` (preferred) or ``manuscript.tex`` in *root*."""
    pdf = root / "manuscript.pdf"
    can_read = may_read_bundle_member if checks_project_files() else files.has
    if can_read(pdf):
        return pdf
    tex = root / "manuscript.tex"
    if can_read(tex):
        return tex
    if checks_project_files():
        raise BundleMissingError(manuscript_unavailable())
    raise BundleMissingError(
        f"no manuscript found in {root} (expected manuscript.pdf or manuscript.tex)"
    )


def _load_claims(
    path: Path, files: MemberFiles = LOCAL_FILES
) -> tuple[list[Claim], str | None]:
    """Parse ``claims.json`` leniently.

    Accepts either:
      - a bare list ``[{...}, {...}]`` (the natural collection shape), or
      - a wrapper ``{"schema": "...", "claims": [{...}, ...]}``.
    """
    text = files.text(path)
    if text is None:
        raise BundleMissingError(f"claims.json not found at {path}")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BundleError(f"claims.json is not valid JSON: {exc}") from exc

    if isinstance(raw, list):
        entries, schema_version = raw, None
    elif isinstance(raw, dict) and "claims" in raw:
        if not isinstance(raw["claims"], list):
            raise BundleError("claims.json: 'claims' key must hold a list")
        entries = raw["claims"]
        # The upstream claim registry's exporter writes the version
        # as "schema_version" (e.g. "1.5"); older bundles use "schema". A
        # numeric schema_version (1.5) is read as its string form; "schema"
        # keeps its string-only contract.
        key = "schema" if "schema" in raw else "schema_version"
        schema_version = raw.get(key)
        if (
            key == "schema_version"
            and isinstance(schema_version, (int, float))
            and not isinstance(schema_version, bool)
        ):
            schema_version = str(schema_version)
        if schema_version is not None and not isinstance(schema_version, str):
            raise BundleError(f"claims.json: {key!r} must be a string when present")
    else:
        raise BundleError(
            "claims.json: top level must be a list or a {'claims': [...]} object"
        )

    return [Claim.from_dict(entry) for entry in entries], schema_version


def _load_dag(path: Path, files: MemberFiles = LOCAL_FILES) -> str:
    """Read ``dag.mmd`` as text; missing file → empty string (renderer skips DAG view)."""
    return files.text(path) or ""


def _load_provenance(
    path: Path, files: MemberFiles = LOCAL_FILES
) -> dict[str, Any]:
    """Parse ``provenance.yaml``; missing or empty file → empty dict."""
    text = files.text(path)
    if not text or not text.strip():
        return {}
    parsed = yaml.safe_load(text)
    if parsed is None:
        return {}
    if not isinstance(parsed, dict):
        raise BundleError("provenance.yaml: top level must be a mapping")
    return parsed


def load(path: str | Path, *, inside: str | Path | None = None) -> Bundle:
    """Load a bundle directory into a :class:`Bundle`.

    Parameters
    ----------
    path
        Directory containing the bundle layout (see module docstring).
    inside
        The project the bundle belongs to, from a host that serves its users'
        projects: the files are read inside it, and a member that is not a
        regular file of the project is a :class:`BundleOutsideProjectError`.
        In a host it is required; the local server, the command line and
        plain Python programs leave it out.

    Returns
    -------
    Bundle
        Fully-resolved bundle ready for the renderer.

    Raises
    ------
    BundleError
        If the directory does not exist, or any required member is missing
        / malformed.
    """
    files = member_files(inside)
    root = files.root(path)
    if not root.is_dir():
        raise BundleMissingError(f"bundle path is not a directory: {root}")

    manuscript_path = _resolve_manuscript(root, files)
    claims_path = root / "claims.json"
    if checks_project_files() and not may_read_bundle_member(claims_path):
        claims, schema_version = [], None
    else:
        claims, schema_version = _load_claims(claims_path, files)
    pdf_anchors_path, pdf_anchors, pdf_noclaim = _apply_pdf_anchors(
        root, manuscript_path, claims
    )
    supplementary_path = _resolve_supplementary(root, files)
    supplement_sidecar, supplement_anchors, supplement_noclaim = (
        _apply_supplementary_anchors(root, supplementary_path, claims)
    )
    sidecars = {"manuscript": pdf_anchors_path}
    if supplementary_path is not None:
        sidecars["supplementary"] = supplement_sidecar
    tex = None
    if manuscript_path.suffix.lower() == ".tex":
        tex = (files.read(manuscript_path) or b"").decode("utf-8", errors="replace")
    mark_in_text(claims, sidecars, project=inside, manuscript_tex=tex)
    dag = _load_dag(root / "dag.mmd", files)
    provenance = _load_provenance(root / "provenance.yaml", files)
    paper_state = _load_paper_state(root / "state.yaml", files)
    figz_dir = root / "figz"

    return Bundle(
        root=root,
        claims=claims,
        dag=dag,
        provenance=provenance,
        manuscript_path=manuscript_path,
        figz_dir=figz_dir,
        schema_version=schema_version,
        paper_state=paper_state,
        stage_stated=_states_lifecycle(root / "state.yaml", files),
        pdf_anchors_path=pdf_anchors_path,
        pdf_anchors=pdf_anchors,
        pdf_noclaim=pdf_noclaim,
        self_proof=load_self_proof(root / SELF_PROOF_FILENAME, files),
        dag_navigation=_load_dag_navigation(
            root / DAG_NAVIGATION_FILENAME, _anchored_claim_ids(claims, manuscript_path)
        )
        if dag
        else {},
        supplementary_path=supplementary_path,
        supplementary_anchors_path=supplement_sidecar,
        supplementary_anchors=supplement_anchors,
        supplementary_noclaim=supplement_noclaim,
    )
