---
description: |
  [TOPIC] Web API
  [DETAILS] The read-only operations a SciTeX host serves for a project's paper.
tags: [scitex-live-paper-web-api]
---

# Web API

This package is the provider of its Web API: `pyproject.toml` publishes
`scitex.apis` → `live-paper = "scitex_live_paper._rest:PLUGIN"`, declared with
the scitex-sdk operation layer. A host serves it at `/api/v1/live-paper/`,
exposes the same operations as MCP tools, and lists them on the Live Paper
page and in its API docs by reading the plugin (nothing is restated by hand).

| operation | request | answer |
|---|---|---|
| `live-paper.papers.list` | `GET /api/v1/live-paper/papers?project=owner/slug` | the project's paper (0 or 1): manuscript, `claim_count`, `claims_by_status`, stage, version, DOI, `self_proof` |
| `live-paper.claims.list` | `GET /api/v1/live-paper/claims?project=…&status=&q=&limit=&cursor=` | claims: id, label, value, type, status, file, line, source file, page |
| `live-paper.claims.get` | `GET /api/v1/live-paper/claims/{claim_id}?project=…` | one claim with source hash, session, producing script, PDF anchor, metadata |

Scopes are `live-paper:papers:read` and `live-paper:claims:read`. All three
only read. The bundle is found with
`scitex_live_paper.project_bundle.project_bundle_dir(root)`
(`data/live_paper/bundle`, then `.scitex/live_paper/bundle`, then the project
root). A bundle or member that is a link or resolves outside the project
answers 403 `live-paper.bundle_outside_project`; a project without a bundle
answers 404 `live-paper.paper_not_found` (an empty list for `papers.list`).

```bash
scitex-sdk api call live-paper.claims.list -p project=owner/slug -p status=verified
```
