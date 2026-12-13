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
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from ._pdf_anchors import _read_sidecar, _valid_anchor, read_pdf_sidecar
from ._self_proof import SELF_PROOF_FILENAME, SelfProof, load_self_proof
from .project_bundle import DAG_NAVIGATION_FILENAME

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from ._types import PaperStage, PaperState

__all__ = ["Bundle", "BundleError", "BundleMissingError", "Claim", "SelfProof", "load"]


# Keys ``state.yaml`` may carry. Anything else is preserved verbatim
# inside ``PaperState`` via field mapping; truly unknown keys are
# ignored (forward-compatible). Mirrors the cautious approach we use
# for ``Claim.extras``.
_STATE_TYPED_FIELDS = frozenset(
    {
        "stage",
        "journal",
        "doi",
        "accepted_at",
        "pinned_commit",
        "version",
        "built_at",
    }
)

#: Stages the loader accepts in ``state.yaml``. Mirrors
#: :data:`scitex_live_paper.PaperStage` — keep in sync.
_VALID_STAGES = frozenset({"draft", "preprint", "in_review", "accepted", "published"})
_DAG_NODE_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,127}")
_DAG_NODE_KINDS = frozenset({"source", "input", "processing", "output", "claim"})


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


def _resolve_manuscript(root: Path) -> Path:
    """Locate ``manuscript.pdf`` (preferred) or ``manuscript.tex`` in *root*."""
    pdf = root / "manuscript.pdf"
    if pdf.exists():
        return pdf
    tex = root / "manuscript.tex"
    if tex.exists():
        return tex
    raise BundleMissingError(
        f"no manuscript found in {root} (expected manuscript.pdf or manuscript.tex)"
    )


def _load_claims(path: Path) -> tuple[list[Claim], str | None]:
    """Parse ``claims.json`` leniently.

    Accepts either:
      - a bare list ``[{...}, {...}]`` (the natural collection shape), or
      - a wrapper ``{"schema": "...", "claims": [{...}, ...]}``.
    """
    if not path.exists():
        raise BundleMissingError(f"claims.json not found at {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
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


def _apply_pdf_anchors(
    root: Path, manuscript_path: Path, claims: list[Claim]
) -> tuple[Path | None, dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Anchor claims from the bundle's PDF anchors sidecar.

    The sidecar is read by :func:`scitex_live_paper._pdf_anchors.read_pdf_anchors`
    (filename precedence, size cap, link refusal, PDF hash and box checks
    are documented there). Its anchors were measured on the exact PDF bytes,
    so an anchor from it replaces any inline ``claim.anchor`` for that claim;
    claims it does not cover keep their inline anchor. Returns the sidecar
    path (``None`` when none was usable), the applied anchors and the
    sidecar's not-a-claim regions.
    """
    sidecar, anchors, noclaim = read_pdf_sidecar(root, manuscript_path)
    for claim in claims:
        if claim.claim_id in anchors:
            claim.extras["anchor"] = dict(anchors[claim.claim_id])
    return sidecar, anchors, noclaim


def _load_dag(path: Path) -> str:
    """Read ``dag.mmd`` as text; missing file → empty string (renderer skips DAG view)."""
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _anchored_claim_ids(claims: list[Claim], manuscript: Path) -> set[str]:
    if manuscript.suffix.lower() != ".pdf":
        return set()
    return {
        claim.claim_id for claim in claims if _valid_anchor(claim.extras.get("anchor"))
    }


def _load_dag_navigation(
    path: Path, anchored_ids: set[str]
) -> dict[str, dict[str, str]]:
    """Read node kinds and retain links only to claims with usable PDF anchors."""
    data = _read_sidecar(path)
    if not isinstance(data, dict):
        return {}
    navigation = {}
    for node_id, record in data.items():
        if not _DAG_NODE_ID.fullmatch(node_id) or not isinstance(record, dict):
            continue
        kind = record.get("kind")
        if not isinstance(kind, str) or kind not in _DAG_NODE_KINDS:
            continue
        node = {"kind": kind}
        claim_id = record.get("claim_id")
        if isinstance(claim_id, str) and claim_id in anchored_ids:
            node["claim_id"] = claim_id
        navigation[node_id] = node
    return navigation


def _load_provenance(path: Path) -> dict[str, Any]:
    """Parse ``provenance.yaml``; missing or empty file → empty dict."""
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return {}
    parsed = yaml.safe_load(text)
    if parsed is None:
        return {}
    if not isinstance(parsed, dict):
        raise BundleError("provenance.yaml: top level must be a mapping")
    return parsed


def _load_paper_state(path: Path) -> PaperState:
    """Parse ``state.yaml`` into :class:`PaperState`; absent → preprint default.

    The ``state.yaml`` schema is intentionally tiny — a flat mapping of
    the :class:`PaperState` fields:

    .. code-block:: yaml

       stage: accepted             # required if file present; one of the
                                   # five PaperStage literals.
       journal: Nature             # optional
       doi: 10.1038/s41586-...     # optional
       accepted_at: 2026-06-01...  # optional ISO-8601 string
       pinned_commit: abc123...    # optional, for M2 re-verify
       version: paper-v0.1         # optional, the paper's own version label
       built_at: 2026-12-03        # optional ISO-8601 date the bundle was built

    Unknown keys are ignored (forward-compatible). Malformed values
    raise :class:`BundleError` with a clear message — never silently
    fall back to the default, that would mask operator typos.
    """
    from ._types import PaperState

    if not path.exists():
        return PaperState()

    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return PaperState()

    parsed = yaml.safe_load(text)
    if parsed is None:
        return PaperState()
    if not isinstance(parsed, dict):
        raise BundleError("state.yaml: top level must be a mapping")

    stage = parsed.get("stage", "preprint")
    if not isinstance(stage, str):
        raise BundleError(
            f"state.yaml: 'stage' must be a string, got {type(stage).__name__}"
        )
    if stage not in _VALID_STAGES:
        raise BundleError(
            f"state.yaml: unknown stage {stage!r} "
            f"(expected one of {sorted(_VALID_STAGES)!r})"
        )

    # All other fields are optional strings; raise loud if a host writes
    # a non-string-coercible value by accident. ``accepted_at`` is a
    # known footgun: an unquoted ``2026-06-01T10:00:00Z`` parses as a
    # ``datetime`` under YAML's implicit timestamp tag, so we coerce
    # those (and dates) to ISO strings on the way through. Anything
    # else non-string is rejected loudly.
    import datetime as _datetime  # noqa: WPS433 — local: only this branch needs it

    kwargs: dict[str, Any] = {"stage": stage}
    for key in (
        "journal",
        "doi",
        "accepted_at",
        "pinned_commit",
        "version",
        "built_at",
    ):
        if key not in parsed:
            continue
        value = parsed[key]
        if value is None:
            continue  # explicit null is equivalent to absent
        if isinstance(value, str):
            kwargs[key] = value
            continue
        if isinstance(value, (_datetime.datetime, _datetime.date)):
            # YAML auto-parsed an ISO timestamp / date for us; convert
            # back to its canonical string so the operator-visible form
            # in PaperState stays a plain str.
            kwargs[key] = value.isoformat()
            continue
        raise BundleError(
            f"state.yaml: {key!r} must be a string, got {type(value).__name__}"
        )

    return PaperState(**kwargs)  # type: ignore[arg-type]


def load(path: str | Path) -> Bundle:
    """Load a bundle directory into a :class:`Bundle`.

    Parameters
    ----------
    path
        Directory containing the bundle layout (see module docstring).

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
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise BundleMissingError(f"bundle path is not a directory: {root}")

    manuscript_path = _resolve_manuscript(root)
    claims, schema_version = _load_claims(root / "claims.json")
    pdf_anchors_path, pdf_anchors, pdf_noclaim = _apply_pdf_anchors(
        root, manuscript_path, claims
    )
    dag = _load_dag(root / "dag.mmd")
    provenance = _load_provenance(root / "provenance.yaml")
    paper_state = _load_paper_state(root / "state.yaml")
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
        stage_stated=(root / "state.yaml").is_file(),
        pdf_anchors_path=pdf_anchors_path,
        pdf_anchors=pdf_anchors,
        pdf_noclaim=pdf_noclaim,
        self_proof=load_self_proof(root / SELF_PROOF_FILENAME),
        dag_navigation=_load_dag_navigation(
            root / DAG_NAVIGATION_FILENAME, _anchored_claim_ids(claims, manuscript_path)
        ) if dag else {},
    )
