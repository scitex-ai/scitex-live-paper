import { withBundleContext } from "./_utils.js";
import { requestError, showRequestError } from "./request-errors.js";
import { buildChain } from "./evidence-chain.js";
import { bindGraphMenu, graphControls } from "../../../../_renderer/assets/graph-controls.js";
import "../../../../_renderer/assets/graph-figure.js";
// groupSiblings: the chain groups files as the drawn graph does.
import "../../../../_renderer/assets/graph-layout.js";
import { t } from "./i18n.js";

// The claim's evidence graph pane. A claim graph (`api/dag?claim_id=`) is
// DISPLAYED, never drawn here: the evidence provider (or a graph-render
// adapter) supplies an SVG drawing with a box per node, shown by the shared
// graph-figure.js as an image with one button per node (contract 1.4.0).
// The bundle-wide graph (`api/dag`, the bundle's dag.mmd) is still drawn by
// the vendored mermaid UMD bundle (`window.mermaid`). Vanilla ES module.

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

let mermaidLoading = null;

/**
 * The vendored mermaid bundle (3 MB) is fetched the first time a bundle graph
 * is drawn, not on every page load: the reader names it in
 * `#live-paper-root[data-mermaid-src]`. Resolves to `window.mermaid` or null.
 */
export function loadMermaid(doc = document) {
  if (window.mermaid) return Promise.resolve(window.mermaid);
  const src = doc.getElementById("live-paper-root")?.dataset.mermaidSrc;
  if (!src) return Promise.resolve(null);
  mermaidLoading ??= new Promise((resolve) => {
    const script = doc.createElement("script");
    script.src = src;
    script.onload = () => resolve(window.mermaid ?? null);
    script.onerror = () => {
      mermaidLoading = null;
      script.remove();
      resolve(null);
    };
    doc.head.append(script);
  });
  return mermaidLoading;
}

const nodeKinds = {
  source: "Source", input: "Input", processing: "Processing", output: "Output", claim: "Claim",
};

function labelNode(node, kind, label) {
  if (!Object.hasOwn(nodeKinds, kind)) return;
  node.dataset.graphKind = kind;
  node.setAttribute("aria-label", t(nodeKinds[kind]) + (label ? ": " + label : ""));
}

function navigateClaim(node, claimId) {
  node.dispatchEvent(new CustomEvent("live-paper:claim", {
    bubbles: true,
    detail: { id: claimId, navigate: true },
  }));
}

function bindBundleNavigation(wrap, navigation) {
  for (const node of wrap.querySelectorAll("svg g.node[id]")) {
    const id = /^flowchart-(.+)-\d+$/.exec(node.id)?.[1];
    if (!id || !Object.hasOwn(navigation, id)) continue;
    const target = navigation[id];
    const spans = [...node.querySelectorAll(".label tspan")];
    const label = spans.map((span) => span.textContent.trim()).join(" ")
      || node.querySelector(".label text")?.textContent.trim();
    labelNode(node, target.kind, label);
    node.setAttribute("role", target.claim_id ? "button" : "img");
    if (!target.claim_id) continue;
    node.setAttribute("tabindex", "0");
    const activate = () => navigateClaim(node, target.claim_id);
    node.addEventListener("click", activate);
    node.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      if (!event.repeat) activate();
    });
  }
}

async function bundleGraph(body) {
  const mermaid = await loadMermaid();
  if (!mermaid) return el("pre", "lp-claim-dag-source", body.mermaid);
  const render = () => {
    // SVG <text> labels, which viewer.css colours for the theme. Mermaid 10
    // reads the flowchart setting; the top-level key alone left HTML labels
    // in <foreignObject>, drawn dark-on-dark and clipped: boxes without names.
    mermaid.initialize?.({ startOnLoad: false, securityLevel: "strict", htmlLabels: false,
      flowchart: { htmlLabels: false } });
    return mermaid.render("lp-dag-" + (++graphSequence), body.mermaid);
  };
  const { svg } = body.graph_sha256 ? await cachedLayout(body.graph_sha256, render) : await render();
  const wrap = el("div", "lp-claim-dag-svg");
  wrap.innerHTML = svg;
  if (body.navigation) bindBundleNavigation(wrap, body.navigation);
  return wrap;
}

export async function renderDagPane(dagBox, claimId, apiBase, options = {}) {
  const { signal, selectReference, requireClaim, onReferences } = options;
  let body;
  try {
    const selector = new URLSearchParams({ claim_id: claimId });
    const url = withBundleContext(apiBase + "dag?" + selector);
    const res = await fetch(url, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal,
    });
    if (!res.ok) throw await requestError(res, dagBox);
    body = await res.json().catch(() => ({}));
    if (requireClaim && body.scope !== "claim") throw new Error(t("No retrieval graph is recorded for this citation."));
  } catch (err) {
    if (signal?.aborted) return;
    showRequestError(dagBox, err, () => {
      dagBox.replaceChildren(el("p", "lp-claim-dag-loading", t("Loading evidence graph…")));
      void renderDagPane(dagBox, claimId, apiBase, options);
    }, "lp-claim-dag-empty");
    return;
  }
  if (signal?.aborted) return;
  const claimScope = body.scope === "claim";
  if (!claimScope && !body.mermaid) {
    dagBox.replaceChildren(el("p", "lp-claim-dag-empty", "DAG unavailable (empty)."));
    return;
  }
  try {
    let wrap;
    let buttons = [];
    // The pane shows the claim's chain as text (evidence-chain.js); the
    // provider's drawing is on the full graph page ("Open full evidence graph").
    const chain = claimScope ? buildChain(body, { stateKey: claimId }) : null;
    if (chain) {
      wrap = el("div", "lp-claim-chain");
      wrap.append(chain.root);
      buttons = chain.buttons;
      // Not shown: the drawing the PDF download ("with selected graph") appends.
      if (body.drawing?.src) {
        const drawing = el("img", "lp-graph-image");
        drawing.hidden = true;
        drawing.alt = "";
        drawing.src = body.drawing.src;
        wrap.append(drawing);
      }
      // As on the drawing (#234): the right-click menu opens or closes every stack.
      if (Number(chain.root.dataset.stacks) > 0) {
        const all = (expanded) => chain.root.dispatchEvent(
          new CustomEvent("lp-graph-stacks", { detail: { expanded } }));
        bindGraphMenu(wrap, [
          { label: t("Expand all stacks"), run: () => all(true) },
          { label: t("Collapse all"), run: () => all(false) },
        ], signal);
      }
    } else if (claimScope && body.drawing) {
      const figure = window.LivePaperGraphFigure.build(body.drawing, {
        alt: "Evidence graph of claim " + claimId,
        stateKey: claimId, // open stacks stay open when the pane draws this graph again
      });
      wrap = el("div", "lp-claim-dag-svg");
      wrap.append(figure.root);
      buttons = figure.buttons;
    } else if (claimScope) {
      wrap = el("p", "lp-claim-dag-empty",
        t("No drawing of this graph is available; its sources are listed below."));
    } else {
      wrap = await bundleGraph(body);
    }
    if (signal?.aborted) return;
    // One quiet heading; the verdict is said once, above (evidence-summary.js).
    const heading = el("h3", "lp-claim-graph-title", t(claimScope ? "Evidence graph" : "Bundle graph"));
    if (body.provider) heading.title = t("Drawn by the evidence provider {name}", { name: body.provider });
    wrap.dataset.evidenceState = body.state || "";
    dagBox.replaceChildren(heading, wrap);
    // No buttons: Ctrl + / − / 0, Ctrl + wheel, pinch and the right-click menu.
    if (wrap.classList.contains("lp-claim-dag-svg")) dagBox.append(graphControls(wrap, signal, t));
    if (claimScope) {
      const graphPage = new URL("../graph.html", new URL(apiBase, location.href));
      graphPage.searchParams.set("claim_id", claimId);
      const link = el("a", "lp-claim-graph-link", t("Open full evidence graph"));
      function updateGraphLink() {
        const theme = document.documentElement.dataset.theme;
        if (theme === "light" || theme === "dark") graphPage.searchParams.set("theme", theme);
        else graphPage.searchParams.delete("theme");
        link.href = withBundleContext(graphPage.href);
      }
      updateGraphLink();
      link.addEventListener("click", updateGraphLink);
      dagBox.append(link);
      bindReferences(dagBox, buttons, body.references, selectReference, body.claim_id, Boolean(chain));
      for (const button of buttons) {
        const id = button.dataset.nodeId;
        if (Object.hasOwn(body.navigation || {}, id)) {
          // The SDK renderer already names claim-scoped controls by type.
          button.dataset.graphKind = body.navigation[id].kind;
        }
        if (body.claim_id) button.addEventListener("click", () => navigateClaim(button, body.claim_id));
      }
      // A graph larger than its pane opens on the claim (graph-controls.js).
      const claimNode = buttons.find((button) => button.dataset.graphKind === "claim");
      if (claimNode) {
        claimNode.dataset.graphFocus = "";
        requestAnimationFrame(() => wrap.dispatchEvent(new Event("lp-graph-focus")));
      }
      onReferences?.(body.references);
    }
  } catch (err) {
    if (signal?.aborted) return;
    dagBox.replaceChildren(el("p", "lp-claim-dag-empty",
      "DAG render failed (" + String((err && err.message) || err) + ")."));
  }
}


function bindReferences(dagBox, buttons, references, selectReference, claimId, listed = false) {
  if (!Array.isArray(references) || !references.length) return;
  const entries = references.map((reference) => ({
    reference,
    node: buttons.find((button) => button.dataset.nodeIndex === String(reference.index)),
  }));
  let activeReference;
  let pinnedReference = false;
  let hoverTimer;
  // The chain already lists every source as a row: no second list.
  const fallback = !listed && (entries.length > 6 || entries.some(({ node }) => !node));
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
    node?.addEventListener("click", select);
    if (list) {
      const item = el("li");
      entry.button = previewButton(label, () => {
        select();
        if (claimId) navigateClaim(entry.button, claimId);
      });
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
    if (!buttons.length) details.open = true;
    details.append(el("summary", null, "Browse sources"), list);
    dagBox.append(details);
  }
}
