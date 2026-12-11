// The provider's assessment of one claim, for the "Selected claim" pane.
// Vanilla ES module. Every value from the data is inserted as text.
//
// Ported from the v0.5.0 in-paper evidence panel: reading-order position,
// previous / next / next-needing-inspection navigation, the provider's
// reason, stated vs source value, locator, provider verdict with its
// checks, where the evidence broke, and a readable list of the graph's runs
// and files.

import { filePathElement } from "./host-links.js";
import { displayHash } from "./hash-display.js";
import { displayValue, figureName, nextInspection, positionText, step } from "./claim-order.js";

const FAILURE_MARK = "⚠";
const NODE_GROUPS = [
  ["process", "Runs"],
  ["input", "Input files"],
  ["output", "Output files"],
];

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function present(value) {
  return value !== null && value !== undefined;
}

function format(value) {
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function same(a, b) {
  try {
    return JSON.stringify(a) === JSON.stringify(b);
  } catch {
    return a === b;
  }
}

function navigation(entry, ctx) {
  const group = el("div", "lp-claim-nav");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", "Claim navigation");
  const choices = [
    ["← Previous claim", "lp-prev-claim", step(ctx.readingOrder, entry.claim_id, -1)],
    ["Next claim →", "lp-next-claim", step(ctx.readingOrder, entry.claim_id, 1)],
    [FAILURE_MARK + " Next needing inspection", "lp-next-inspection",
      nextInspection(ctx.inspectionOrder, entry.claim_id)],
  ];
  for (const [label, className, target] of choices) {
    const button = el("button", "stx-button " + className, label);
    button.type = "button";
    if (target === null) button.disabled = true;
    else {
      button.dataset.targetClaim = target;
      button.addEventListener("click", () => ctx.navigate(target));
    }
    group.append(button);
  }
  return group;
}

function values(entry, sourceLinks, figure) {
  const source = entry.source || {};
  const list = el("dl", "lp-claim-values");
  const row = (term, ...description) => {
    const dd = el("dd");
    dd.append(...description);
    list.append(el("dt", null, term), dd);
    return dd;
  };
  const absent = (text) => el("span", "lp-value-absent", text);
  const code = (value) => el("code", null, format(value));
  // Values read as the manuscript states them (`5000`, not `{"value":5000}`).
  const shown = (value) => el("code", null, displayValue(value, entry.stated_text) ?? format(value));
  const details = el("details", "lp-claim-verification-details");
  details.append(el("summary", null, "Verification details"));
  // A figure claim states `\ref{fig:...}`: it reads as the figure's name.
  const stated = figure ? el("code", null, figureName(figure)) : present(entry.stated_value) ? shown(entry.stated_value) : absent("not stated");
  row("Stated value", stated);
  if (source.value_reported) {
    const differs = present(entry.stated_value) && !same(source.value, entry.stated_value);
    const dd = row("Source value", shown(source.value),
      differs ? el("strong", null, " ≠ differs from the stated value") : "");
    if (differs) dd.className = "lp-value-differs";
  } else {
    row("Source value", absent("not reported by the evidence provider"));
  }
  row("Source", source.file ? filePathElement(document, source.file, sourceLinks) : absent("none linked"));
  row("Locator", present(source.locator) ? code(source.locator) : absent("none"));
  const where = entry.location || {};
  if (where.file) row("In the text", code(where.file + (where.line ? ":" + where.line : "")));
  const verdict = entry.provider_status;
  if (verdict?.name) {
    row("Provider verdict", code(verdict.name + (present(verdict.code) ? " (" + verdict.code + ")" : "")));
  }
  return list;
}

function broke(entry) {
  const failing = entry.failing_nodes || [];
  const box = el("div", "lp-claim-evidence-broke");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", "Where the evidence broke");
  box.append(el("p", null, `Where the evidence broke (${failing.length} node${failing.length === 1 ? "" : "s"}):`));
  const list = el("ul", "lp-failing-nodes");
  for (const node of failing) {
    const item = el("li");
    item.dataset.failure = node.failure || "";
    item.append(el("span", "lp-failure-badge", FAILURE_MARK + " " + (node.failure_label || node.failure)),
      " " + (node.kind || "node") + " ", el("code", null, node.label),
      node.detail ? " · " + node.detail : "");
    list.append(item);
  }
  box.append(list);
  return box;
}

function nodeList(graph) {
  const nodes = Array.isArray(graph?.nodes) ? graph.nodes : [];
  const box = el("div", "lp-graph-node-groups");
  for (const [kind, title] of NODE_GROUPS) {
    const group = nodes.filter((node) => node.kind === kind);
    if (!group.length) continue;
    box.append(el("h4", null, `${title} (${group.length})`));
    const list = el("ul", "lp-graph-node-list");
    list.dataset.kind = kind;
    for (const node of group) {
      const item = el("li");
      const script = kind === "process" && typeof node.script?.file === "string" ? node.script.file : null;
      item.append(el("code", null, script || node.label));
      if (script && script !== node.label) item.append(" · " + node.label);
      if (node.hash) item.append(" ", displayHash(node.hash));
      if (node.external) item.append(" (external)");
      if (node.failure) item.append(el("span", "lp-failure-badge", " " + FAILURE_MARK + " " + node.failure.kind));
      list.append(item);
    }
    box.append(list);
  }
  return box.childElementCount ? box : null;
}

/**
 * Append the assessment of packet *entry* to *pane*.
 * ctx: {readingOrder, inspectionOrder, navigate(id), sourceLinks}.
 */
export function renderEvidenceSummary(pane, entry, ctx) {
  const box = el("section", "lp-evidence-summary");
  box.setAttribute("aria-label", "Evidence assessment");
  const state = el("p", "lp-claim-status lp-evidence-state", `${entry.symbol ?? ""} ${entry.label ?? entry.state}`.trim());
  state.dataset.status = entry.state;
  box.append(state, el("p", "lp-claim-position", positionText(ctx.readingOrder, ctx.inspectionOrder, entry.claim_id)),
    navigation(entry, ctx));
  const details = el("details", "lp-claim-verification-details");
  details.append(el("summary", null, "Verification details"));
  // A figure claim states `\ref{fig:...}`; the reader quotes its caption instead.
  const quoted = ctx.figure?.caption ?? (ctx.figure ? null : entry.stated_text);
  if (quoted) {
    const quote = el("p", "lp-claim-quote");
    quote.append(el("q", null, quoted));
    details.append(quote);
  }
  const reason = el("p", "lp-claim-reason");
  reason.append(el("strong", null, "Reason: "), entry.reason ?? "");
  details.append(reason, el("h3", null, "Stated vs source"), values(entry, ctx.sourceLinks, ctx.figure));
  if (Array.isArray(entry.details) && entry.details.length) {
    const checks = el("ul", "lp-claim-checks");
    checks.setAttribute("aria-label", "Provider checks");
    for (const detail of entry.details) checks.append(el("li", null, format(detail)));
    details.append(el("h3", null, "Checks"), checks);
  }
  if (entry.failing_nodes?.length) box.append(broke(entry));
  box.append(details);
  pane.append(box);
  return box;
}

/** Append the minimal graph's runs and files as a readable list (or why there is no graph). */
export function renderGraphNodes(pane, entry) {
  const nodes = nodeList(entry.graph);
  const box = el("details", "lp-graph-nodes");
  box.setAttribute("aria-label", "Evidence graph nodes");
  box.append(el("summary", null, "Runs and files in the minimal graph"));
  if (nodes) box.append(nodes);
  else if (entry.graph_error) box.append(el("p", "lp-claim-dag-empty", "No evidence graph: " + entry.graph_error));
  else return null;
  pane.append(box);
  return box;
}
