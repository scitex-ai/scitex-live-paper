import { withBundleContext } from "./_utils.js";
import { graphControls } from "../../../../_renderer/assets/graph-controls.js";

// The claim's evidence graph pane (`api/dag` drawn with the vendored mermaid
// UMD bundle, `window.mermaid`): hash-keyed layout cache, zoom/pan
// controls, and graph nodes bound to their file previews. Vanilla ES module.

let graphSequence = 0;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

export function previewButton(label, action) {
  const button = el("button", null, label);
  button.type = "button";
  button.addEventListener("click", action);
  return button;
}

const graphLayouts = new Map();
const maxLayouts = 32;

export function invalidateEvidenceGraphs() {
  graphLayouts.clear();
}

function cachedLayout(hash, render) {
  const hit = graphLayouts.get(hash);
  if (hit) {
    graphLayouts.delete(hash);
    graphLayouts.set(hash, hit);
    return hit;
  }
  const rendered = Promise.resolve().then(render).catch((error) => {
    if (graphLayouts.get(hash) === rendered) graphLayouts.delete(hash);
    throw error;
  });
  graphLayouts.set(hash, rendered);
  if (graphLayouts.size > maxLayouts) graphLayouts.delete(graphLayouts.keys().next().value);
  return rendered;
}

export async function renderDagPane(dagBox, claimId, apiBase, { signal, selectReference, requireClaim, onReferences } = {}) {
  let body;
  try {
    const selector = new URLSearchParams({ claim_id: claimId });
    const url = withBundleContext(apiBase + "dag?" + selector);
    const res = await fetch(url, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal,
    });
    body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.error || ("dag request failed: " + res.status));
    if (requireClaim && body.scope !== "claim") throw new Error("No retrieval graph is recorded for this citation.");
  } catch (err) {
    if (signal?.aborted) return;
    dagBox.replaceChildren(el("p", "lp-claim-dag-empty",
      String((err && err.message) || "Evidence graph unavailable.")));
    return;
  }
  if (signal?.aborted) return;
  if (!body.mermaid) {
    dagBox.innerHTML = "";
    dagBox.appendChild(el("p", "lp-claim-dag-empty", "DAG unavailable (empty)."));
    return;
  }
  if (!window.mermaid) {
    dagBox.innerHTML = "";
    const pre = el("pre", "lp-claim-dag-source", body.mermaid);
    dagBox.appendChild(pre);
    return;
  }
  try {
    const render = () => {
      window.mermaid.initialize?.({ startOnLoad: false, securityLevel: "strict", htmlLabels: false });
      return window.mermaid.render("lp-dag-" + (++graphSequence), body.mermaid);
    };
    const { svg } = body.graph_sha256
      ? await cachedLayout(body.graph_sha256, render)
      : await render();
    if (signal?.aborted) return;
    const title = body.scope === "claim" ? "Evidence graph" : "Bundle graph";
    const heading = el("h3", "lp-claim-graph-title", title);
    if (body.provider) heading.append(" (" + body.provider + ")");
    const wrap = el("div", "lp-claim-dag-svg");
    wrap.dataset.evidenceState = body.state || "";
    wrap.innerHTML = svg;
    dagBox.replaceChildren(heading);
    if (selectReference && body.reason) {
      const status = el("p", "lp-claim-trace-status", body.state === "supported"
        ? "Recorded trace verified" : body.reason);
      status.dataset.state = body.state;
      dagBox.append(status);
    }
    dagBox.append(graphControls(wrap, signal), wrap);
    if (body.scope === "claim") {
      const graphPage = new URL("../graph.html", new URL(apiBase, location.href));
      graphPage.searchParams.set("claim_id", claimId);
      const link = el("a", "lp-claim-graph-link", "Open full evidence graph");
      function updateGraphLink() {
        const theme = document.documentElement.dataset.theme;
        if (theme === "light" || theme === "dark") graphPage.searchParams.set("theme", theme);
        else graphPage.searchParams.delete("theme");
        link.href = withBundleContext(graphPage.href);
      }
      updateGraphLink();
      link.addEventListener("click", updateGraphLink);
      dagBox.append(link);
      bindReferences(dagBox, wrap, body.references, selectReference);
      onReferences?.(body.references);
    }
  } catch (err) {
    if (signal?.aborted) return;
    dagBox.innerHTML = "";
    dagBox.appendChild(el("p", "lp-claim-dag-empty",
      "DAG render failed (" + String((err && err.message) || err) + ")."));
  }
}


function bindReferences(dagBox, graph, references, selectReference) {
  if (!Array.isArray(references) || !references.length) return;
  const nodes = [...graph.querySelectorAll("g.node")];
  const entries = references.map((reference) => ({
    reference,
    node: nodes.find((element) => element.id.startsWith("flowchart-" + reference.id + "-")),
  }));
  let activeReference;
  let pinnedReference = false;
  let hoverTimer;
  const fallback = entries.length > 6 || entries.some(({ node }) => !node);
  const list = fallback ? el("ul", "lp-claim-references") : null;

  function activate(entry, pin = false) {
    if (pinnedReference && !pin) return;
    if (pin) pinnedReference = true;
    const { reference, node } = entry;
    if (activeReference === reference.id) return;
    activeReference = reference.id;
    for (const other of entries) {
      const selected = other === entry;
      other.node?.setAttribute("aria-pressed", String(selected));
      other.node?.classList.toggle("lp-source-highlight", selected);
      other.button?.setAttribute("aria-pressed", String(selected));
    }
    if (selectReference) selectReference(reference);
    else node?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }

  for (const entry of entries) {
    const { reference, node } = entry;
    const role = { input: "Input", output: "Output", process: "Run" }[reference.kind];
    const label = (role ? role + " " : "") + (reference.script_file || reference.label);
    const select = () => activate(entry, true);
    const preview = () => activate(entry);
    if (node) {
      node.setAttribute("role", "button");
      node.setAttribute("tabindex", "0");
      node.setAttribute("aria-label", label);
      node.setAttribute("aria-pressed", "false");
      node.addEventListener("click", select);
      node.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        select();
      });
    }
    if (list) {
      const item = el("li");
      entry.button = previewButton(label, select);
      entry.button.setAttribute("aria-pressed", "false");
      item.append(entry.button);
      list.append(item);
    }
    if (!selectReference) continue;
    for (const control of [node, entry.button].filter(Boolean)) {
      control.addEventListener("pointerenter", () => {
        clearTimeout(hoverTimer);
        hoverTimer = setTimeout(() => { if (control.isConnected) preview(); }, 80);
      });
      control.addEventListener("pointerleave", () => clearTimeout(hoverTimer));
      control.addEventListener("focus", preview);
    }
  }

  if (list) {
    const details = el("details");
    details.append(el("summary", null, "Browse sources"), list);
    dagBox.append(details);
  }
}
