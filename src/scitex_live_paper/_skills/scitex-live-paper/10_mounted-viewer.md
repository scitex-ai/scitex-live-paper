---
description: |
  [TOPIC] Mounted viewer and evidence ports
  [DETAILS] Source-backed LivePaper mounted viewer and evidence ports.
tags: [scitex-live-paper-mounted-viewer]
---

# Mounted viewer and evidence ports

The host supplies `mount(resolver=...)`. The resolver authorizes the current
request and returns a `BundleContext` for its allowed bundle directory; API
requests need the same authorization as the page. Use a canonical API prefix
ending in `/api/` (for example `/apps/live-paper/api/`). A full app page uses
`RendererOptions(embed_mode=False)`; an iframe can explicitly request embed
mode. The full viewer owns one canonical SDK header with its project picker.

From 0.2.18 the browser preserves explicit `project`/`working_dir` selectors
on same-origin API and PDF requests, preserving each tab's bundle selection.
These selectors never grant access. The host must still check project access
and containment, including symlinked resources, on every request.

The authorized dispatcher also serves `paper.html`, `graph.html?claim_id=…`,
`review.json`, `review.txt` and installed-only assets. A host may set
`BundleContext.evidence_report` to a neutral report snapshot and
`resource_root` to an already authorized absolute directory. Otherwise the
report is `evidence-report.json` inside the bundle, and text is rooted at the
bundle directory. The report's `project_root` is never storage authority.
Absolute text paths must stay inside the authorized root; traversal, symlinks
and special files are refused. Every page/resource retains host selectors and
passes through the same resolver. GETs never invoke an evidence provider or
modify the snapshot/manuscript. Missing reports are not silently synthesized.

`api/live-status` reads every file on each claim's path again (the scripts,
inputs and outputs of its graph; bundle first, then `resource_root`) and gives
each claim ONE `present` state: `unchanged`, `changed`, `mismatch`,
`as_recorded` (the files do not travel with this copy), `not_checked` with a
`reason`, or `checking` while large files are read in the background
(`pending`: ask again). Every view shows that state; never compute one in the
browser, and never show green for a file that was not read. `status` tells of
the cited file alone, `update` of a project file newer than the paper's own
copy. Files the author keeps out of the published project stand in
`<project>/.scitex/live-paper/config.yaml` as `not_published`, a list of
`{path, reason}` (a file or a folder; readers see both). Absent, they leave
the record standing (`as_recorded`, with the reason); present, they are
compared as any other file. `outside_not_published: <reason>` in the same file
gives the reason for all inputs the record found outside the project. Where the
cited result file was read again and agrees, `present.held_in` names it; the
state stays `as_recorded`. The line above all claims counts the numbers that
rest on such files.
Limits: `SCITEX_LIVE_PAPER_MAX_CHECK_FILE_BYTES` (256 MiB),
`SCITEX_LIVE_PAPER_MAX_CHECK_TOTAL_BYTES` (1 GiB). The reader asks on
`BundleContext.live_check_triggers` — `open`, `visible`, `focus`, `button`
(再確認), opt-in `interval:<sec>`; default all but the interval.
Set `BundleContext.rebuild_url` to
show a "Rebuild" button that POSTs the changed claims; build a NEW version.
A bundle's `evidence-report.live.json` (values re-read by the provider, each
claim with an `update`) decides intact claims and gives old → new numbers;
`BundleContext.live_url` (GET) is called before each check to rewrite it.

Apps never write into Live Paper's folders: they call
`scitex_live_paper.register_bundle(project_root, bundle_dir, app=...,
live_url=..., rebuild_url=...)`; `project_bundle_dir` opens the newest
registration first. `.scitex/writer/live-paper/bundle` still opens but is
deprecated (DeprecationWarning).

The Django settings `SCITEX_LIVE_PAPER_MAX_REPORT_BYTES` and
`SCITEX_LIVE_PAPER_MAX_TEXT_BYTES` default to 64 MiB per report and 4 MiB of
manuscript text per request. Responses are private/no-store; pages permit only
same-origin scripts. Verify graph interactions and cross-project refusals in
the actual deployed browser before treating a host integration as accepted.

Claim anchors use PDF-space page/bbox data. Figure evidence resolves through
the figure port; snippets/claim graphs need adapters supplied by the consumer.
Anchored comments use claim, page-region or quote targets and persist in
`live-paper-comments.json` beside the bundle. The archive action persists an
event-log sidecar. Test these writes with an isolated bundle copy, preserving
existing manuscripts, comments and provenance.

Verify actual PDF pages, overlays, header placement, and an anchored-comment
round trip in the deployed browser. Unit tests and provider availability do
not establish that Writer or Journal has adopted this viewer. Re-verify controls
may report fallback (`unassessed`) results when no evidence provider is installed; do not call that a real
scientific verification.
