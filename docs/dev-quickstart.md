# Dev quickstart

This is the short loop for working on `scitex-live-paper` itself —
install the package in editable mode, render the in-tree fixture
bundle, open the resulting site, and you have the M1 read-only
renderer running end-to-end.

> **Before you read this, read the [README](../README.md).** The
> README pins the **boundary**: `scitex-live-paper` is a thin
> consumer of the claim model — the `Claim` / status / DAG schema is
> owned upstream by the claim registry that produces `claims.json`,
> and evidence states come from an evidence provider through the
> [evidence-provider contract](evidence-provider-contract.md). This
> doc deliberately does **not** re-document those schemas.

---

## 1. Install

From a fresh checkout (Python ≥ 3.10):

```bash
git clone https://github.com/ywatanabe1989/scitex-live-paper.git
cd scitex-live-paper
git switch develop
python -m venv .venv && source .venv/bin/activate
pip install -e '.[test]'
# To exercise the M2 live re-verify path end-to-end, add Django and
# install any package that implements the evidence-provider contract:
# pip install -e '.[test,django]'
```

The `[project.scripts]` entry registers a console script, so:

```bash
scitex-live-paper --version
scitex-live-paper --help
scitex-live-paper render --help
```

…all work after the editable install.

### Want to exercise M2 (live re-verify)?

See [`docs/dev/m2-reverify-runbook.md`](dev/m2-reverify-runbook.md)
for the full operator-facing trace: install matrix, all four M2
HTTP surfaces, the `re_verify_enabled` SPA gate, the
graceful-degradation cheatsheet, and hub-mount notes.

## 2. Render the fixture bundle

A minimal accepted-manuscript bundle lives in-tree at
[`tests/scitex_live_paper/fixtures/bundle-min/`](../tests/scitex_live_paper/fixtures/bundle-min/).
Render
it into a throwaway site directory:

```bash
scitex-live-paper render tests/scitex_live_paper/fixtures/bundle-min --out /tmp/live-paper-site
```

### Prefer realistic example contents? Use `example-project-mnist`

[`examples/example-project-mnist/`](../examples/example-project-mnist/)
is the seed bundle for the shared `example-project-mnist` example
project (writer / live-paper / agentic-journal): a computed MNIST
demo — real MNIST pixels, logistic-regression + kNN test accuracies,
claim anchors over the accuracy figure. Regenerate it with:

```bash
python examples/make_example_project_mnist.py  # needs scikit-learn + matplotlib
scitex-live-paper render examples/example-project-mnist --out /tmp/live-paper-mnist \
  --project-label example-project-mnist
```

On SciTeX Hub the same directory is served live at
`/apps/live-paper/?working_dir=<absolute path to the bundle>`.

This emits the full M1 site layout (see `_cli.render_site`):

```
/tmp/live-paper-site/
├── index.html       # landing page → links to viewer / claims / dag
├── viewer.html      # PDF.js + claim-anchor overlay
├── claims.html      # claims sidebar + per-claim panel
├── dag.html         # mermaid DAG + click-to-claim
├── claims.json      # copied from bundle (read-only)
├── manuscript.pdf   # copied from bundle
└── assets/
    ├── pdfjs/       # vendored — no CDN
    ├── mermaid/     # vendored — no CDN
    └── *.css, *.js
```

Open `index.html` straight from `file://` — every asset is vendored,
no server required (static content reads fine; the live PDF viewer
needs module scripts, so browsers restrict it to `http(s)` — serve
the directory for the full viewer):

```bash
xdg-open /tmp/live-paper-site/index.html   # Linux
open    /tmp/live-paper-site/index.html    # macOS
# Full viewer with live PDF over local http instead:
# python -m http.server --directory /tmp/live-paper-site 8000
```

Library-mode call (same site, programmatic):

```python
from scitex_live_paper._cli.render import render_site

result = render_site("tests/scitex_live_paper/fixtures/bundle-min", "/tmp/live-paper-site")
print(result.index_html, result.viewer_html, result.claims_html, result.dag_html)
```

## 3. Run the tests

```bash
pytest -q
```

The suite covers the loader, every renderer surface, and the CLI
end-to-end. New tests follow STX-TQ — see existing files under
`tests/` for the AAA-block convention.

---

## Bundle layout contract

The renderer accepts a directory laid out as follows. **Field-level
semantics are owned upstream** — this section only fixes the
file-level contract.

```
bundle/
├── manuscript.pdf      (or manuscript.tex — PDF preferred in M1)
├── claims.json         # claim list — schema owned by the upstream claim registry
├── dag.mmd             # mermaid DAG source — owned by the upstream claim registry
├── dag-navigation.json # optional node types and PDF claim targets
├── figz/               # figure blobs (figz / pltz)  — owned by scitex-writer
├── manuscript.pdf-anchors.json  # optional claim positions — owned by scitex-writer
└── provenance.yaml     # hash-linked artefacts; sessions[<id>].script names
                        # the script that produced a claim's source file
```

### Authority — do not re-document

| File             | Schema authority      | Where to read                                                                                       |
|------------------|-----------------------|-----------------------------------------------------------------------------------------------------|
| `claims.json`    | **bundle producer** (the provenance tool that exported the bundle) | that producer's own documentation — claim records and verification statuses |
| `dag.mmd`        | **bundle producer**   | same as above — its provenance graph, mermaid-formatted                                             |
| `dag-navigation.json` | **bundle producer** | Optional mapping from Mermaid flowchart node IDs to node types and anchored claim IDs. |
| `figz/`          | **`scitex-writer`**   | [scitex-writer README](https://github.com/ywatanabe1989/scitex-writer#readme) — figure blob layout  |
| `provenance.yaml`| **bundle producer**   | session / file / hash graph backing each claim's source link                                        |

For example, `{"Read": {"kind": "processing"}, "Plot": {"kind": "output",
"claim_id": "claim_a1b2c3d4e5f6"}}` describes two nodes in `dag.mmd`.
The supported node kinds are `source`, `input`, `processing`, `output`, and
`claim`. In the reader, a click, Enter, or Space on a node linked to a
registered PDF anchor opens that claim. A node with only a kind is labelled
and styled as that kind.

The in-tree loader (`scitex_live_paper.bundle`) deserialises only the
fields the renderer needs (`claim_id`, `file_path`, `claim_type`,
`status`, source hashes, anchors, …) and stashes every other key
under `Claim.extras`. **Forward-compatible** by design: if the producer
adds a field, it flows through untouched. If the renderer needs to
*use* a new field, open the upstream issue against the bundle producer
first — never invent or extend the claim shape here.

### Fixture as living spec

[`tests/scitex_live_paper/fixtures/bundle-min/`](../tests/scitex_live_paper/fixtures/bundle-min/) is the
canonical minimum bundle: 3 claims (`verified` / `stale` /
`registered`), a toy mermaid DAG, a placeholder PDF. Its
[README](../tests/scitex_live_paper/fixtures/bundle-min/README.md) restates the
boundary: when the producer bumps the claim schema, refresh the fixture —
do **not** extend the loader.

---

## Where the Django app pattern comes from

M3 (mount on `scitex-hub` at `/apps/live-paper/`) is shipped, and the
package directory is shaped for it. The Django pattern is
mirrored from
[`scitex_writer._django`](https://github.com/ywatanabe1989/scitex-writer/tree/main/src/scitex_writer/_django):

- single SPA-shell view (the `viewer_page` analog) + a
  `<path:endpoint>` `api_dispatch` that routes into a `HANDLERS`
  registry,
- standalone-mode bootstrap (`_server.py`, `_standalone_urls.py`) for
  local dev,
- cloud consumption via a thin wrapper that injects `working_dir`.

`scitex-writer`'s `viewer/` is the **authoring preview** (private,
editable). `scitex-live-paper` is the **published** counterpart —
post-acceptance, public, agent-re-verifiable. Same Django shape,
opposite side of the accept boundary.

The `_django/` skeleton has landed (M3 shipped): near-verbatim copy of the `scitex_writer._django`
structure, with the handlers swapped for the read-only viewer /
claims / DAG endpoints. `scitex_writer._django` remains the pattern
reference for future handler additions — new endpoints land in the
`HANDLERS` registry, never inline in `views.py`.

---

## Where things are

| Path                                       | What                                              |
|--------------------------------------------|---------------------------------------------------|
| `src/scitex_live_paper/_cli/`            | CLI entry (subcommands `render`/`serve`/`info`/`validate`/`hub-manifest`/`mcp`, `render_site`) |
| `src/scitex_live_paper/bundle.py`          | Bundle loader (`load`, `Bundle`, `Claim`, `BundleError`) |
| `src/scitex_live_paper/_renderer/`         | Per-surface renderers (viewer, claims, dag, index) + vendored assets |
| `src/scitex_live_paper/_django/`           | Django app (M3 shipped): SPA shell + `HANDLERS` API dispatcher + SDK `serve` launcher |
| `src/.../_django/static/live_paper/js/`  | SPA modules: `viewer.js` boot chrome + detail-on-anchor, overlays (`pickAnchor` extras fallback), claim detail + DAG, re-verify (reason tooltips), archive sidecar |
| `src/scitex_live_paper/ports/`             | Ports/events contract (§2–§4): protocols, registry, entry-point discovery, conformance kit |
| `src/scitex_live_paper/_mcp_server.py`     | MCP tools projecting the Python API (+ `skills_list`/`skills_get` pair) |
| `tests/scitex_live_paper/fixtures/bundle-min/` | Minimal accepted-bundle fixture                   |
| `tests/{custom,integration,e2e,smoke}/`    | Docs-sync pins, cross-package gate, workflows, CLI smoke (STX-TQ) |
