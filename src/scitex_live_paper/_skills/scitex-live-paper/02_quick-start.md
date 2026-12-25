---
description: |
  [TOPIC] Bundle rendering
  [DETAILS] Source-backed LivePaper bundle rendering.
tags: [scitex-live-paper-quick-start]
---

# Bundle rendering

A bundle is a **directory** containing `manuscript.pdf` (or `.tex`) and
`claims.json`; optional `dag.mmd`, `provenance.yaml`, `state.yaml` and `figz/`
carry graph, provenance, lifecycle and figures. Claims mirror the upstream claim registry's fields.
A scitex-writer project can ship `manuscript.pdf-anchors.json` beside the PDF
(the older name `pdf-anchors.json` is also read; the writer's name is tried
first). When its `pdf_sha256` matches the PDF, its positions are used for the
claims it lists, replacing any inline `anchor`. Symlinked, oversized (> 1 MiB)
or stale sidecars and invalid boxes are ignored. The sidecar's optional
`noclaim` list (`[{"page", "bbox"}]`, written for scitex-writer's `\noclaim{}`,
its word-count line and author block) is `Bundle.pdf_noclaim`; the coverage
check never flags anything inside those regions.

An optional supplement travels with the manuscript under scitex-writer's names:
`supplementary.pdf`, `supplementary.pdf-anchors.json` (same schema; no legacy
name) and `supplementary.pdf-citation-verification.json`. A claim printed in the
supplement gets `extras["supplementary_anchor"]` (`extras["anchor"]` stays the
manuscript's), `Bundle.documents` lists `manuscript` and `supplementary`,
`api/pdf?doc_type=supplementary` serves it, the reader and the one-file export
show a Main / Supplementary switch, the coverage scan reads both PDFs (each
finding names its `document`), and citation verdicts are merged per key so a
reference cited in both PDFs counts once. `validate` checks the supplement's
sidecars and reports them when the PDF is missing. `provenance.yaml` `sessions[<source_session>].script` is shown
as each claim's producing script (`source_file` is the data file it was read from).

A claim may name the page of the app where its number was made:

```json
"source_page": {"url": "/apps/forms/runs/4f/?answer=q1:up", "label": "See the forms"}
```

`url` is a page below `/apps/<app>/` on the same site, in ASCII, without `..`, a
backslash or an encoded slash; `label` is plain text of at most 40 characters, without it
the reader says "Open the source page"; check marks are taken out of it. The pane of the chosen number then has one link
beside the evidence, never as part of the check: Live Paper has not looked at that page,
and the app decides who may. An unusable value drops the field with one line in the log.
The link appears only in a reader that a host site serves, not in an export.

An optional `self-proof.json` is a reproduction receipt written by the paper
project's `make self-proof` (every claim re-derived from a fresh clone with a
throwaway store). Only the versioned contract keys are read: `schema` (any
string ending in `/self-proof/v1`), `verdict` (`PASS`/`FAIL`), `finished_at`,
`source.commit`, `source.ref`, `claims.{ok,committed,verified}` and `failures`.
It is exposed as `Bundle.self_proof` and as `self_proof` in the review packet,
and the reader shows it as one line under the claim summary ("self-proof:
ok/committed claims re-derived from a fresh checkout on DATE", or a warning
naming the first failure). Absent → nothing is shown; malformed → ignored with a
logged warning, never an error.

From a source checkout, use the committed demo without downloading/training:

```bash
scitex-live-paper validate examples/example-project-mnist
scitex-live-paper render examples/example-project-mnist --out /tmp/mnist-live-paper-site
```

Use a new output directory: rendering overwrites its generated pages. Open
`index.html` or serve that output directory locally. The demo's registered
claims and computed sample numbers are not certified research findings.
