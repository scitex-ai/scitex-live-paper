"""Parse a bundle's ``state.yaml`` into :class:`~._types.PaperState`.

Split from :mod:`.bundle` (which re-exports ``_load_paper_state``): the
lifecycle stage, journal metadata, the paper's own version label and, under
``paper_version:``, its version record (contract ``paper-version/2``).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from ._files._members import LOCAL_FILES, MemberFiles

if TYPE_CHECKING:  # pragma: no cover - import cycle guard
    from ._types import PaperState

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


def _states_lifecycle(path: Path, files: MemberFiles = LOCAL_FILES) -> bool:
    """Whether ``state.yaml`` says anything about the paper's stage.

    A file that holds only a ``paper_version:`` names a version, no stage: a
    magazine article is not "Not peer-reviewed" because it has a version.
    """
    text = files.text(path)
    if text is None:
        return False
    stated = yaml.safe_load(text)
    return not isinstance(stated, dict) or bool(set(stated) - {"paper_version"})


def _load_paper_state(path: Path, files: MemberFiles = LOCAL_FILES) -> PaperState:
    """Parse ``state.yaml`` into :class:`PaperState`; absent → preprint default.

    The ``state.yaml`` schema is intentionally tiny — a flat mapping of
    the :class:`PaperState` fields:

    .. code-block:: yaml

       stage: accepted             # one of the five PaperStage literals; may be
                                   # left out beside a paper_version
       journal: Nature             # optional
       doi: 10.1038/s41586-...     # optional
       accepted_at: 2026-06-01...  # optional ISO-8601 string
       pinned_commit: abc123...    # optional, for M2 re-verify
       version: paper-v0.1         # optional, the paper's own version label
       built_at: 2026-12-03        # optional ISO-8601 date the bundle was built
       paper_version:              # optional, contract paper-version/2
         schema: paper-version/2
         tag: v1.2.0               # or null
         name: Spring issue, v1.2  # optional, shown instead of the tag
         commit: a1b2c3d4e5f6      # optional
         date: 2026-12-14          # optional
         dirty: false              # optional

    Unknown keys are ignored (forward-compatible). Malformed values
    raise :class:`BundleError` with a clear message — never silently
    fall back to the default, that would mask operator typos.
    """
    from ._types import PaperState
    from .bundle import BundleError

    text = files.text(path)
    if not text or not text.strip():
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

    # The paper's version record (paper-version/2), the same contract a host
    # hands over; a malformed record is an operator error, reported loudly.
    if parsed.get("paper_version") is not None:
        from ._paper_version import PaperVersion

        try:
            kwargs["paper_version"] = PaperVersion.from_mapping(parsed["paper_version"])
        except ValueError as exc:
            raise BundleError(f"state.yaml: 'paper_version': {exc}") from None

    return PaperState(**kwargs)  # type: ignore[arg-type]


# EOF
