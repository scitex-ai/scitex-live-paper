# mermaid vendored bundle

`mermaid.min.js` is an **unmodified copy** of the official
[`mermaid`](https://www.npmjs.com/package/mermaid) v10.9.4 UMD build,
fetched from `cdn.jsdelivr.net/npm/mermaid@10.9.4/dist/mermaid.min.js`.

This is the only copy in the package. The Django SPA (`viewer.html` /
`viewer_embed.html`) loads it with a plain `<script>` tag, and the static
renderer copies it into exported sites (`scitex_live_paper._vendor`).

We use the UMD bundle (rather than the chunk-split ESM build) so a page only
needs a single `<script>` tag and no second-tier fetches, keeping the
"self-contained, no CDN" boundary. It is loaded as a classic script (UMD global
`window.mermaid`), NOT as an ES module; `claim-details.js` feature-detects
`window.mermaid` and falls back to mermaid source text when absent.

Licence: MIT (see [mermaid-js/mermaid](https://github.com/mermaid-js/mermaid)).

To refresh:

```bash
VER=10.9.4  # bump as needed
cd src/scitex_live_paper/_django/static/live_paper/js/vendor/
curl -fsSL \
  "https://cdn.jsdelivr.net/npm/mermaid@${VER}/dist/mermaid.min.js" \
  -o mermaid.min.js
```

Then bump the version reference in
``scitex_live_paper._renderer.dag.MERMAID_VERSION``.
