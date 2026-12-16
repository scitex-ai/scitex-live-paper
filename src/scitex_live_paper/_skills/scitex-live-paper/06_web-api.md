---
description: |
  [TOPIC] Web API
  [DETAILS] The operations a SciTeX host serves for a project's paper, one per page action.
tags: [scitex-live-paper-web-api]
---

# Web API

This package is the provider of its Web API: `pyproject.toml` publishes
`scitex.apis` → `live-paper = "scitex_live_paper._rest:PLUGIN"`, declared with
the scitex-sdk operation layer. A host serves it at `/api/v1/live-paper/`,
exposes the same operations as MCP tools (`live_paper_<resource>_<verb>`), and
lists them on the Live Paper page and in its API docs by reading the plugin
(nothing is restated by hand).

| operation | request | answer |
|---|---|---|
| `live-paper.papers.list` | `GET /api/v1/live-paper/papers?project=owner/slug` | the project's paper (0 or 1): manuscript, `claim_count`, `claims_by_status`, stage, version, DOI, `self_proof`, `legend` (the Key), `formats` |
| `live-paper.papers.download` | `POST /api/v1/live-paper/papers/download` `{project, format}` | `download_url` (signed, 15 min), `expires_at`, `filename`, `content_type`, `size_bytes`, `sha256`; `format` = `pdf` (default), `tex`, `claims`, `bundle` (zip) |
| `live-paper.claims.list` | `GET /api/v1/live-paper/claims?project=…&status=&type=&q=&limit=&cursor=` | claims: id, label, value, type, status, file, line, source file, page |
| `live-paper.claims.get` | `GET /api/v1/live-paper/claims/{claim_id}?project=…` | one claim with source hash, session, producing script, PDF anchor, metadata and `evidence` (the evidence pane's trace) |
| `live-paper.citations.list` | `GET /api/v1/live-paper/citations?project=…&status=` | citations with their verification status |
| `live-paper.comments.list` | `GET /api/v1/live-paper/comments?project=…&claim_id=&page=` | comments, oldest first |
| `live-paper.comments.get` | `GET /api/v1/live-paper/comments/{comment_id}?project=…` | one comment |
| `live-paper.comments.create` | `POST /api/v1/live-paper/comments` `{project, body, target, kind}` | the new comment (201); `target` is `{claim_id}`, `{page[, bbox]}` or `{quote}` |

Scopes: `live-paper:papers:read`, `live-paper:claims:read`,
`live-paper:citations:read`, `live-paper:comments:read`, and
`live-paper:comments:write` for `comments.create`, which also needs project
write access, an `Idempotency-Key` and passes the host's storage check. The
caller is the comment's author.

The bundle is found with
`scitex_live_paper.project_bundle.project_bundle_dir(root)`
(`.scitex/writer/live-paper/bundle`, then `data/live_paper/bundle`, then
`.scitex/live_paper/bundle`, then the project root). A bundle or member that is a link or resolves outside the project
answers 403 `live-paper.bundle_outside_project`; a project without a bundle
answers 404 `live-paper.paper_not_found` (an empty list for `papers.list`).

Downloads stay JSON: the host signs the link (`scitex_sdk.host.download_link`)
and streams the bytes with their content type and an attachment
`Content-Disposition`; the link is fetched without a token.

```bash
scitex-sdk api call live-paper.papers.download -p project=owner/slug -p format=pdf
curl -o paper.pdf "https://scitex.ai$(jq -r .data.download_url answer.json)"
```

Page actions without an operation: Share (a URL of the page, no state),
Open Repository (a link to the project), the PDF theme (kept in the browser),
the highlighted PDF exports (drawn in the browser from `papers.download` and
the claims' anchors), and Re-verify (runs the evidence provider; off unless
the paper enables it).
