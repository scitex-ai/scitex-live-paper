---
description: |
  [TOPIC] Python API
  [DETAILS] Source-backed LivePaper python api.
tags: [scitex-live-paper-python-api]
---

# Python API

`scitex_live_paper.bundle.load(path)` loads a bundle directory and returns
`Bundle` with manuscript, claims, graph, provenance and paper lifecycle state.
`BundleSource` supports a directory, existing Bundle or resolver callable.
`BundleContext` carries that source, API base, `RendererOptions`, `PaperState`
and optional renderer registry for a per-request host mount.

`scitex_live_paper.ports.Registry` maps `figure`, `snippet` and `claim-graph`
to adapters. `FigzFigureAdapter` is the bundled figure provider; other adapters
are injected by consumers. `translate_consumer_payload` normalizes port aliases
or anchored comment payloads without importing Writer or Journal. `EventBus`
provides the Python-side event interface. See `ports/protocols.py` and
`docs/dev/ports-events-contract.md` in the checkout for adapter contracts.

Claim graphs are displayed, never drawn here (contract 1.4.0).
`scitex_live_paper.evidence.claim_drawing(entry)` returns what every surface
shows: the report's `graph.rendering`, else a drawing from the installed
`graph-render` adapter (`render_graph(graph, options)`; scitex-clew provides
one), else `None` (the node list is shown). The graph-rendering engine is
figrecipe's (`figrecipe.diagram.render_graph`); scitex-clew supplies the data.

Static rendering is currently exposed by
`scitex_live_paper._cli.render.render_site(bundle_path, out_dir, project_label=...)`;
this module path is internal and may change. Prefer the CLI for a stable render
entry point. Do not invent a top-level `render()` API.

### Repository file previews

Use `scitex_live_paper.evidence.preview.preview_file(name, content)` to
preview recorded bytes in Python without Django. The same module provides
`preview_byte_limit` and `PreviewError`. Pass bytes from the caller's authorized
file access after checking the recorded hash. In a mounted app,
`preview.json` resolves the claim and graph node and applies those checks
before it calls the library. Archive listings reuse the recorded filename and require no preview registration.
A compressed text or table (`x.csv.gz`) shows its first lines, other gzip files their metadata.
