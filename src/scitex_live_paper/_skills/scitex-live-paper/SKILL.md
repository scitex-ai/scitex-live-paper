---
name: scitex-live-paper
description: |
  [WHAT] Render manuscript bundles as PDF viewers with claim overlays, comments, provenance pages and injectable evidence ports.
  [WHEN] Use for LivePaper bundle validation/rendering, mounted viewer context, PDF overlays/comments, or integrating figure/snippet/claim-graph adapters. Scientific verification remains owned by the evidence provider.
  [HOW] Install scitex-live-paper; use the bundle and renderer APIs or CLI. Add [server] for the Django viewer and [mcp] for agent tools. Follow the linked task-specific notes.
tags: [scitex-live-paper]
primary_interface: python
interfaces:
  python: 2
  cli: 1
  mcp: 2
  django: 3
  skills: 2
---

# SciTeX Live Paper

The renderer consumes the claims in claims.json and preserves unknown fields; it does not
create another claim schema or establish that a claim is verified.

- [01_installation.md](01_installation.md) — extras and import checks
- [02_quick-start.md](02_quick-start.md) — validate and render a real bundle
- [03_python-api.md](03_python-api.md) — public bundle, context and port APIs
- [04_cli-reference.md](04_cli-reference.md) — CLI commands and output boundaries
- [05_mcp-tools.md](05_mcp-tools.md) — tool and packaged skill discovery
- [06_web-api.md](06_web-api.md) — Web API operations a host serves for a project's paper
- [10_mounted-viewer.md](10_mounted-viewer.md) — host authorization, URL context, overlays and comments
- [11_architecture.md](11_architecture.md) — package ownership, components, connectors, and the shared paper-workflow architecture
- [12_ai-reviews.md](12_ai-reviews.md) — show the reviews an AI wrote of a paper: records, settings, what is refused
- [20_env-vars.md](20_env-vars.md) — runtime settings actually read by the standalone server

The source checkout includes `examples/example-project-mnist`, a labeled
three-page demo with registered claims and regeneration provenance. A Journal
submission `bundle.yaml` by itself is not a LivePaper bundle directory.

Register every reported result with a stable claim ID and an exact output locator.
For a numeric table, give each evidence-bearing cell its own registration.
Use the versioned `review.json` packet to inspect unresolved claims first. The
mounted `claim.json?claim_id=<id>` also returns one claim's source and graph.
Ask the author to approve the final wording and source assignment. An agent can
propose that assignment and repair the trace. Keep unresolved submissions as
preprints.

A new application that needs a PDF viewer with regions and comments uses
scitex-rich-pdf (`@scitex/rich-pdf`, located with
`scitex_rich_pdf.get_frontend_package_dir()`). The `./pdf-provider` export of
`scitex_live_paper.get_frontend_package_dir()` stays for existing consumers.
The SDK owns raster/text/link layers; the provider owns overlay/comment
lifecycle; consumers own URL/auth/DTO adapters. Do not import the native
`pdf-viewer.js` bundle adapter into other applications. See the repository
`docs/rich-pdf-provider.md` contract.
