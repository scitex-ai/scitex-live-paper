# SciTeX Live Paper (<code>scitex-live-paper</code>)

<p align="center">
  <a href="https://scitex.ai">
    <img src="docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="80">
  </a>
</p>

<p align="center"><b>The web-readable foundation for live, AI-verifiable research papers.</b></p>

<p align="center">
  <a href="https://scitex-live-paper.readthedocs.io/">Full Documentation</a> · <code>uv pip install "scitex-live-paper[all]"</code>
</p>

<!-- scitex-badges:start -->
<p align="center">
  <a href="https://pypi.org/project/scitex-live-paper/"><img src="https://img.shields.io/pypi/v/scitex-live-paper?label=pypi" alt="pypi"></a>
  <a href="https://pypi.org/project/scitex-live-paper/"><img src="https://img.shields.io/pypi/pyversions/scitex-live-paper?label=python" alt="python"></a>
  <a href="https://scitex-live-paper.readthedocs.io/"><img src="https://img.shields.io/readthedocs/scitex-live-paper?label=docs" alt="docs"></a>
</p>
<p align="center">
  <a href="https://github.com/scitex-ai/scitex-live-paper/actions/workflows/pytest.yml"><img src="https://img.shields.io/github/actions/workflow/status/scitex-ai/scitex-live-paper/pytest.yml?branch=develop&label=tests" alt="tests"></a>
  <a href="https://codecov.io/gh/scitex-ai/scitex-live-paper"><img src="https://img.shields.io/codecov/c/github/scitex-ai/scitex-live-paper/develop?label=cov" alt="cov"></a>
</p>
<!-- scitex-badges:end -->

---

## Problem and Solution

| # | Problem | Solution |
|---|---------|----------|
| 1 | **A PDF is dead** — you cannot click a claim, see the code that produced it, re-run it, or check provenance. | **Live-paper renderer** — turns an accepted manuscript bundle into a page where every claim is hash-linked to the executable artefact that produced it. |
| 2 | **Verification rots** — a badge stamped at acceptance says nothing about whether the claims still hold after the code moved on. | **Live re-verify** — `verify` endpoints ask the installed [evidence provider](docs/evidence-provider-contract.md) about the live project, so the badge tracks re-review. |
| 3 | **Claim-model drift** — every consumer re-defines `Claim` slightly differently until nothing interoperates. | **Deliberately thin consumer** — the claim model is owned upstream by the claim registry that produced `claims.json`; this package reads it, never extends it. |

## Quick Start

### Try it first

Load a miniature paper bundle from local files. The example creates the manuscript and an empty claim list.

```bash
pip install scitex-live-paper
```

Copy this into `example.py` and run `python example.py`.

```python
from pathlib import Path

from scitex_live_paper.bundle import load

folder = Path("example-paper")
folder.mkdir()
(folder / "manuscript.tex").write_text(
    "\\section{Measurements}\nExample with two readings.\n", encoding="utf-8"
)
(folder / "claims.json").write_text("[]", encoding="utf-8")

bundle = load(folder)
print(bundle.manuscript_path.name)
print(f"{len(bundle.claims)} claims")
```

It prints:

```text
manuscript.tex
0 claims
```

### Your own bundle

Here, `./bundle/` is a folder containing an existing manuscript and its claim file.

```python
from scitex_live_paper import bundle

loaded = bundle.load("./bundle/")
print(len(loaded.claims), "claims,", loaded.paper_state.stage)
```

```bash
# Render the static site (viewer + claims sidebar + DAG + index)
scitex-live-paper render ./bundle/ --out ./site/
```

## Demo

From a checkout of this repository, open the bundled MNIST example in the
local viewer:

```bash
pip install "scitex-live-paper[server]"
scitex-live-paper serve examples/example-project-mnist
```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) to read the PDF and
browse the three registered claims. Stop the server with Ctrl+C.

A runnable load-and-summarise demo lives in
[`examples/example_live_paper.py`](examples/example_live_paper.py)
(run every example with
[`examples/00_run_all.sh`](examples/00_run_all.sh)):

```bash
python examples/example_live_paper.py
# bundle: bundle-min
# claims: 3
# manuscript: manuscript.pdf
# paper stage: preprint
```

## Installation

```bash
uv pip install "scitex-live-paper[all]"
```

<details>
<summary><strong>Extras matrix</strong></summary>

| Extra | Pulls | For |
|-------|-------|-----|
| `django` | `django>=4.2` | standalone `serve` + `scitex-hub` mount |
| `server` | `django>=4.2` + `scitex-sdk[gui]` | `serve` via the SDK workspace shell (superset of `django`) |
| `mcp` | `fastmcp>=2.0` | MCP server for agents |
| `pdf` | PyMuPDF | scan PDFs for claim coverage and preview PDF evidence inline |
| `stats` | SciTeX Stats | preview statistical test results as a table |
| `docs` | Sphinx, MyST, and documentation extensions | build the architecture and generated CLI reference |
| `test` | pytest, build, and schema validators | run the test suite |
| `all` | all the extras above | install the listed features and tools together |

</details>

<sub><b>Table 1.</b> Optional-dependency extras.</sub>

live-paper depends on no evidence provider. Without one installed, the
M2 `api/claim/verify` and `api/claims/verify` endpoints stay reachable
but degrade gracefully (every per-claim response carries
`fallback: true`, `status: "unassessed"` and a clear reason); install
any package that implements the
[evidence-provider contract](docs/evidence-provider-contract.md) to get
real evidence states.

> **Working on `scitex-live-paper` itself?** See
> [Dev quickstart](docs/dev-quickstart.md) — editable install, render
> the in-tree fixture bundle, bundle-layout contract, and where the
> Django app pattern is mirrored from.

## Architecture

`scitex-live-paper` is **deliberately thin**. It is a **consumer /
rendering layer**, not an authority on claims. If a feature requires
extending the claim or DAG model, **the change belongs upstream in
the claim registry that produces `claims.json`**, not here.

```mermaid
flowchart TD
    bundle["accepted manuscript bundle<br/>(LaTeX + claims.json + DAG + figz + provenance)"] --> lp["scitex-live-paper<br/>(thin renderer)"]
    lp --> viewer["viewer (PDF.js)"]
    lp --> claims["claims panel"]
    lp --> dag["DAG nav (mermaid)"]
    lp --> badge["badge (verification status)"]
```

<sub><b>Figure 1.</b> Bundle in, four surfaces out — the package renders, upstream owns the models.</sub>

| Concern | Owner | This package's role |
|---------|-------|---------------------|
| `Claim` data model, `claims.json` statuses, DAG | the upstream claim registry | reads only — never defines, never mutates |
| Evidence state + claim graph per claim | any evidence provider | renders the contract's report (`scitex_live_paper.evidence`) |
| Manuscript bundle layout | `scitex-writer` | ingests the bundle as-is |
| Acceptance + re-review verdicts | `scitex-agentic-journal` | receives accepted bundle, surfaces badge |
| Auth / Django app surface | `scitex-hub` | mounted on `/apps/live-paper/` (M3 shipped) |

<sub><b>Table 2.</b> Ownership boundaries — who owns what.</sub>

The [paper-workflow architecture](https://scitex-live-paper.readthedocs.io/en/latest/architecture.html)
defines application, component, library and connector ownership across the
paper packages.

In a Hub project, a figure claim in `claims.json` can include a `recipe_path`
such as `figures/summary.recipe.yaml`, relative to that project's root. The
figure popup can then open the working recipe in a matching installed app.
The report continues to display its bundled figure until a new bundle is published.

## Roadmap

| Milestone | Status | Goal |
|-----------|--------|------|
| **M1** | shipped | Read-only static-site renderer for an accepted bundle (CLI) |
| **M2** | shipped | Live re-verify (`api/claim/verify` + `api/claims/verify` + SPA Re-verify button) — see [runbook](docs/dev/m2-reverify-runbook.md) |
| M3 | shipped | Django app on `scitex-hub` at `/apps/live-paper/` + standalone SDK GUI app (`serve`, 0.2.x) |
| M4 | pending | Re-review badge fed from `scitex-agentic-journal` |
| M5 | future | Public DOI landing page (sandbox → Zenodo → JaLC) |

<sub><b>Table 3.</b> Milestone roadmap.</sub>

Issues for M1 are filed in this repo — see [open issues](https://github.com/scitex-ai/scitex-live-paper/issues).

## 3 Interfaces

<details open>
<summary>🐍 <strong>Python API</strong> ⭐⭐⭐ — <code>import scitex_live_paper</code></summary>

```python
from scitex_live_paper import BundleContext, BundleSource, PaperState, bundle

loaded = bundle.load("./bundle/")
```

</details>

<details>
<summary>💻 <strong>CLI</strong> ⭐⭐ — <code>scitex-live-paper</code></summary>

`scitex-live-paper render ./bundle/ --out ./site/` emits the static
site; `scitex-live-paper serve ./bundle/` boots the standalone SDK
GUI app pinned to a bundle (requires the `[server]` extra; add
`--project-root DIR` to see the page as a host with the whole project shows
it). Install `scitex-live-paper[pdf]` for coverage scans and inline PDF
evidence previews. `python -m
scitex_live_paper` works too. Agent-facing surfaces: `scitex-live-paper mcp`
(FastMCP tools projecting the Python API, `[mcp]` extra) and the
`scitex.livepaper.renderers` entry-point group + conformance kit for
external figure/snippet/claim-graph adapters — see
[consumer guide](docs/dev/consumer-integration-guide.md).

</details>

<details>
<summary>🌐 <strong>Django app</strong> ⭐⭐⭐ — <code>/apps/live-paper/</code></summary>

Mounted under `scitex-hub` at `/apps/live-paper/` (M3 shipped): SPA shell +
`<path:endpoint>` API dispatcher backed by the `HANDLERS` registry.
Host apps inject per-request bundle resolution via
`scitex_live_paper.mount(resolver=...)`. The same engine also runs
standalone: `scitex-live-paper serve ./bundle/` boots the SDK
workspace shell (`scitex_sdk.app.embed.run_standalone`) for local
use, demo, and testability.

Set `theme: light`, `theme: dark`, or `theme: auto` in a Git project's
`.scitex/live-paper/config.yaml` to set its viewer appearance. Standalone
uses `$SCITEX_DIR/live-paper/config.yaml` (default `~/.scitex`) when the
project does not set a theme, and the SDK keeps the browser's saved
appearance preference. Hosted project settings apply to the reader pane
only. A host can override them with an explicit `RendererOptions.theme`.
Without a project setting or explicit renderer theme, the reader follows
the browser or host appearance. Hosted user settings require a user-storage
capability. Appearance settings do not change the served manuscript PDF.

The same mount serves `paper.html`, `graph.html?claim_id=…`, `review.json`,
`review.txt`, and the installed page assets. Supply `evidence-report.json`
(the neutral evidence-report contract) in the bundle directory, or pass a
trusted `BundleContext(evidence_report=report, resource_root=authorized_root, …)`.
The resource root defaults to the bundle directory. Paths in the report never
grant access outside that root; symlinks and non-regular files are refused.
Page, graph and asset links retain the request's project and working-directory
selectors, and every request still passes through the host resolver. These
read routes consume a snapshot without running an evidence provider or changing
manuscript values. A viewer with a report offers **Read manuscript with evidence**.

Django settings `SCITEX_LIVE_PAPER_MAX_REPORT_BYTES` (default 64 MiB) and
`SCITEX_LIVE_PAPER_MAX_TEXT_BYTES` (default 4 MiB across manuscript files) bound
the request's reads. Secure descriptor-relative reads require POSIX support;
an unavailable capability returns 503. Missing, refused, invalid and oversized
resources return 404, 403, 400 and 413 respectively.

</details>

## Environment Variables

| Variable | Set by | Read by | Purpose |
|----------|--------|---------|---------|
| `SCITEX_LIVE_PAPER_BUNDLE` | `serve` CLI / operator | bundle cache | bundle path pinned for the process |
| `SCITEX_LIVE_PAPER_EVIDENCE_PROVIDER` | operator | re-verify endpoints | entry-point name of the evidence provider (default: the single installed one) |
| `SCITEX_LIVE_PAPER_EVIDENCE_ROOT` | operator | re-verify endpoints | project root handed to the provider (default: the bundle root) |

<sub><b>Table 4.</b> Environment variables referenced by this package.</sub>

## SciTeX Ecosystem

```mermaid
flowchart LR
    writer["scitex-writer"] -->|manuscript bundle| lp["<b>scitex-live-paper</b>"]
    clew["scitex-clew"] -->|evidence-report 1.3.0<br/>entry point, no import| lp
    lp -->|claim-aware adapter| rp["scitex-rich-pdf"]
    lp -->|mounted app| hub["scitex-hub"]
```

<p align="center"><sub><b>Figure 2.</b> scitex-live-paper and the packages it is most often used with.</sub></p>

- **scitex-writer** owns the manuscript and the bundle layout; live-paper ingests the bundle as-is.
- **scitex-clew** is an evidence provider. live-paper never imports it: clew owns the adapter and reports through the [evidence-report contract](docs/evidence-provider-contract.md) 1.3.0, found by the `scitex.livepaper.renderers` entry point. Any other provider can implement the same contract.
- **scitex-rich-pdf** is the PDF viewer (regions, comments, feed); live-paper supplies the claim-aware adapter. See [rich PDF provider](docs/rich-pdf-provider.md).
- **scitex-hub** hosts the Django app and authentication; **scitex-sdk** supplies the shared App/UI contracts and PDF rendering.

Hosted readers require SciTeX SDK 0.5.44 or later. Set the project root on the
reader's `BundleContext.resource_root` and supply the host's project file rules.
A host can register rules with the SDK or pass them as `BundleContext.file_places`.
For guests, explicitly allow the paper's public files and keep members-only
material restricted. Apply the same rules to copies that include material from
a restricted file.

## Part of SciTeX

`scitex-live-paper` is part of [**SciTeX**](https://scitex.ai).

>Four Freedoms for Scientific Research
>
>0. The freedom to **run** your research anywhere — your machine, your terms.
>1. The freedom to **study** how every step works — from raw data to final manuscript.
>2. The freedom to **redistribute** your workflows, not just your papers.
>3. The freedom to **modify** any module and share improvements with the community.
>
>AGPL-3.0 — because we believe research infrastructure deserves the same freedoms as the software it runs on.

---

<p align="center">
  <a href="https://scitex.ai" target="_blank"><img src="docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="40"/></a>
</p>
