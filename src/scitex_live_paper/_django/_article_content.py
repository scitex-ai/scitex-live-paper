"""Apply the hosted file policy to materialized article content."""

import json
from collections.abc import Mapping
from dataclasses import replace
from functools import cache, partial
from pathlib import Path

from .._files._project_access import (
    is_article_guest,
    manuscript_unavailable,
    may_read_bundle_member,
    may_read_file,
    project_root,
)
from .._types import PaperState
from ..bundle import SUPPLEMENTARY_ANCHOR, SUPPLEMENTARY_FILENAME, BundleMissingError
from .._renderer._figures import FIGURE_MEDIA_TYPES
from ..project_bundle import DAG_NAVIGATION_FILENAME
from ._guest_evidence import graph_parts, guest_report, node_files
from ._guest_evidence import mapping as _mapping


def _allows_reference(bundle, name):
    if not isinstance(name, str) or not name:
        return False
    path = Path(name)
    if path.is_absolute():
        return path.is_relative_to(project_root()) and may_read_file(path)
    if ".." in path.parts or not path.parts or "\\" in name or "\x00" in name:
        return False
    # Older bundles can name files relative to the bundle. Check every
    # existing candidate so an allowed copy cannot authorize a private one.
    candidates = tuple(dict.fromkeys((project_root() / path, bundle.root / path)))
    existing = tuple(candidate for candidate in candidates if candidate.exists())
    return all(may_read_file(candidate) for candidate in existing or candidates[:1])


def _report_dependencies(report, row):
    location = _mapping(row.get("location"))
    source = _mapping(row.get("source"))
    update = _mapping(row.get("update"))
    names = [location.get("file"), source.get("file"), update.get("source")]
    base, graph = graph_parts(report, row)
    supports = set()
    # Offline exports can include the shared graph before inline overrides.
    for node in (*(base.get("nodes") or ()), *(graph.get("nodes") or ())):
        node = _mapping(node)
        names.extend(node_files(node))
        if node.get("kind") == "claim":
            supports.update(
                text
                for key in ("id", "label")
                if isinstance(text := node.get(key), str)
            )
    return names, supports


def _registry_dependencies(bundle, claim):
    names = (
        claim.file_path,
        claim.source_file,
        claim.extras.get("project_source"),
        bundle.producing_script(claim),
        claim.extras.get("recipe_path"),
    )
    supports = claim.extras.get("supports")
    return names, {s for s in supports if isinstance(s, str)} if isinstance(
        supports, list
    ) else set()


def _blocked_claims(bundle, claims, reports, *, denied=()):
    """Block derived claims transitively when their recorded inputs are refused."""
    blocked = set(denied)
    edges = {}
    rows = [
        (claim.claim_id, *_registry_dependencies(bundle, claim)) for claim in claims
    ]
    for report in reports:
        if isinstance(report, Mapping) and isinstance(report.get("claims"), list):
            rows.extend(
                (row["claim_id"], *_report_dependencies(report, row))
                for row in report["claims"]
                if isinstance(row, Mapping) and isinstance(row.get("claim_id"), str)
            )
    names_to_check = {
        name for _, names, _ in rows for name in names if isinstance(name, str)
    }
    readable = {name for name in names_to_check if _allows_reference(bundle, name)}
    for claim_id, names, supports in rows:
        edges.setdefault(claim_id, set()).update(supports)
        if any(
            name is not None and (not isinstance(name, str) or name not in readable)
            for name in names
        ):
            blocked.add(claim_id)
    while True:
        dependent = {claim_id for claim_id, refs in edges.items() if refs & blocked}
        if dependent <= blocked:
            return blocked
        blocked.update(dependent)


def _limited_extras(bundle, extras):
    safe = {
        key: extras[key] for key in ("anchor", SUPPLEMENTARY_ANCHOR) if key in extras
    }
    figure = extras.get("figure_id")
    if (
        isinstance(figure, str)
        and figure not in {"", ".", ".."}
        and "/" not in figure
        and chr(92) not in figure
        and chr(0) not in figure
        and any(
            may_read_file(bundle.figz_dir / (figure + suffix))
            for suffix in FIGURE_MEDIA_TYPES
        )
    ):
        safe["figure_id"] = figure
    return safe


def _guest_registry(bundle, allows):
    """Drop the private original only when a readable bundle copy exists."""
    claims = []
    copies = set()
    for claim in bundle.claims:
        original = claim.extras.get("project_source")
        if original is not None and not allows(original) and allows(claim.source_file):
            path = Path(claim.source_file)
            candidates = (project_root() / path, bundle.root / path)
            if any(p.is_relative_to(bundle.root) and p.is_file() for p in candidates):
                extras = {
                    k: v for k, v in claim.extras.items() if k != "project_source"
                }
                claim = replace(claim, extras=extras)
                copies.add(claim.claim_id)
        claims.append(claim)
    return claims, copies


class ArticleContent:
    """One request's projection of the bundle and prepared report."""

    def __init__(self, bundle, report, live):
        self.original = bundle
        self.report = report
        self.live_report = live
        self.is_guest = is_article_guest()
        self._allows = cache(partial(_allows_reference, bundle))
        self.claim_ids = {claim.claim_id for claim in bundle.claims}
        self.registry, self.limited = (
            _guest_registry(bundle, self.allows)
            if self.is_guest
            else (bundle.claims, set())
        )
        reports = []
        denied = set()
        for snapshot in (report, live):
            projected, limited, refused = self._guest_report(snapshot)
            reports.append(projected)
            self.limited.update(limited)
            denied.update(refused)
        self.registry_allowed = may_read_bundle_member(bundle.root / "claims.json")
        self.report_allowed = may_read_file(bundle.root / "evidence-report.json")
        if not self.report_allowed and (bundle.root / "evidence-report.json").is_file():
            denied.update(claim.claim_id for claim in bundle.claims)
        self.provenance_allowed = may_read_file(bundle.root / "provenance.yaml")
        if not self.provenance_allowed and (bundle.root / "provenance.yaml").is_file():
            denied.update(
                claim.claim_id for claim in bundle.claims if claim.source_session
            )
        self.blocked = _blocked_claims(bundle, self.registry, reports, denied=denied)
        self.bundle = self._project_bundle()

    def allows(self, name):
        return isinstance(name, str) and self._allows(name)

    def _guest_report(self, report):
        if not self.is_guest:
            return report, set(), set()
        return guest_report(report, self.allows, self.limited, self.claim_ids)

    def _project_bundle(self):
        bundle = self.original
        root = bundle.root
        if not may_read_bundle_member(bundle.manuscript_path):
            raise BundleMissingError(manuscript_unavailable())
        supplement = bundle.supplementary_path
        if supplement is not None and not may_read_file(supplement):
            supplement = None
        anchors = bundle.pdf_anchors_path
        has_anchors = anchors is not None and may_read_file(anchors)
        supplement_anchors = bundle.supplementary_anchors_path
        has_supplement_anchors = (
            supplement is not None
            and supplement_anchors is not None
            and may_read_file(supplement_anchors)
        )
        claims = []
        if self.registry_allowed:
            for claim in self.registry:
                if claim.claim_id in self.blocked:
                    continue
                extras = claim.extras.copy()
                if claim.claim_id in self.limited:
                    # Unstructured provider extras may also describe withheld nodes.
                    extras = _limited_extras(bundle, extras)
                    claim = replace(
                        claim,
                        source_session=None,
                        source_hash=None,
                        status="registered",
                        verified_at=None,
                    )
                if anchors is not None and not has_anchors:
                    extras.pop("anchor", None)
                if not has_supplement_anchors:
                    extras.pop(SUPPLEMENTARY_ANCHOR, None)
                # A preloaded placement may include results from private
                # compiled manuscript files. Keep just authorized PDF anchors.
                in_text = claim.in_text
                if extras.get("anchor") or extras.get(SUPPLEMENTARY_ANCHOR):
                    in_text = True
                elif in_text is True:
                    in_text = None
                claims.append(replace(claim, extras=extras, in_text=in_text))
        supplement_on_disk = root / SUPPLEMENTARY_FILENAME
        self.complete = (
            self.registry_allowed
            and not self.blocked
            and not self.limited
            and supplement == bundle.supplementary_path
            and (supplement is not None or not supplement_on_disk.is_file())
        )
        dag = bundle.dag if self.complete and may_read_file(root / "dag.mmd") else ""
        stated = may_read_file(root / "state.yaml")
        ids = {c.claim_id for c in claims}
        return replace(
            bundle,
            claims=claims,
            schema_version=bundle.schema_version if self.registry_allowed else None,
            provenance=(bundle.provenance if self.provenance_allowed else {}),
            paper_state=bundle.paper_state if stated else PaperState(),
            stage_stated=stated and bundle.stage_stated,
            self_proof=bundle.self_proof
            if self.complete and may_read_file(root / "self-proof.json")
            else None,
            dag=dag,
            dag_navigation=(
                bundle.dag_navigation
                if dag and may_read_file(root / DAG_NAVIGATION_FILENAME)
                else {}
            ),
            pdf_anchors_path=anchors if has_anchors else None,
            pdf_anchors={k: v for k, v in bundle.pdf_anchors.items() if k in ids}
            if has_anchors
            else {},
            pdf_noclaim=bundle.pdf_noclaim if has_anchors else [],
            supplementary_path=supplement,
            supplementary_anchors_path=supplement_anchors
            if has_supplement_anchors
            else None,
            supplementary_anchors=(
                {k: v for k, v in bundle.supplementary_anchors.items() if k in ids}
                if has_supplement_anchors
                else {}
            ),
            supplementary_noclaim=bundle.supplementary_noclaim
            if has_supplement_anchors
            else [],
        )

    def archive_member(self, name):
        if name.startswith("figz/"):
            return self.allows_figure(Path(name).stem)
        if name in {"manuscript.pdf", "manuscript.tex", "supplementary.pdf"}:
            return True
        return self.complete

    def claims_json(self):
        """Serialize the reviewed registry for the offline reader."""
        rows = [{**claim.extras, **vars(claim)} for claim in self.bundle.claims]
        for row in rows:
            row.pop("extras")
        return json.dumps({"schema": self.bundle.schema_version, "claims": rows})

    def allows_figure(self, stem):
        if not self.registry_allowed:
            return False
        visible = {claim.claim_id for claim in self.bundle.claims}
        return all(
            claim.claim_id in visible
            for claim in self.original.claims
            if claim.extras.get("figure_id") == stem
        )

    def visible_report(self, report, *, live=False):
        if not self.report_allowed or report is None:
            return None
        if not isinstance(report, Mapping) or not isinstance(
            report.get("claims"), list
        ):
            return None
        if any(
            not isinstance(row, Mapping) or not isinstance(row.get("claim_id"), str)
            for row in report["claims"]
        ):
            return None
        report, projected, refused = self._guest_report(report)
        blocked = self.blocked | refused
        if live:
            blocked = _blocked_claims(
                self.original,
                self.registry,
                (report,),
                denied=blocked,
            )
        ids = {claim.claim_id for claim in self.bundle.claims}
        rows = [
            row
            for row in report["claims"]
            if row["claim_id"] not in blocked
            and (row["claim_id"] not in self.limited or row["claim_id"] in projected)
            and (
                row["claim_id"] in ids
                or self.registry_allowed
                and not self.original.claims
            )
        ]
        # Only carry graphs referenced by retained rows.
        refs = {_mapping(row.get("graph")).get("ref") for row in rows}
        metadata = {
            key: report[key]
            for key in (
                "schema",
                "schema_version",
                "provider",
                "checked_at",
                "project_name",
            )
            if key in report
        }
        if self.limited or projected:
            metadata["provider"] = {"name": "Article evidence"}
            metadata.pop("project_name", None)
        return {
            **metadata,
            "claims": rows,
            "graphs": {
                key: graph
                for key, graph in _mapping(report.get("graphs")).items()
                if key in refs
            },
        }
