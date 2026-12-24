// The provider's assessment of one claim, for the "Selected claim" pane.
// Vanilla ES module. Every value from the data is inserted as text.
//
// Ported from the v0.5.0 in-paper evidence panel: reading-order position,
// previous / next / next-needing-inspection navigation, the provider's
// reason, stated vs source value, locator, provider verdict with its
// checks, where the evidence broke, and a readable list of the graph's runs
// and files.

import { fileNameElement } from "./host-links.js";
import { displayHash } from "./hash-display.js";
import { displayValue, figureName, nextInspection, placeText, positionText, step } from "./claim-order.js";
import { readerLanguage, t } from "./i18n.js";
import { verificationLine } from "./verification.js";

const FAILURE_MARK = "⚠";
const NODE_GROUPS = [
  ["process", t("Runs")],
  ["input", t("Input files")],
  ["output", t("Output files")],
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
  group.setAttribute("aria-label", t("Claim navigation"));
  const choices = [
    [t("← Previous claim"), "lp-prev-claim", step(ctx.readingOrder, entry.claim_id, -1)],
    [t("Next claim →"), "lp-next-claim", step(ctx.readingOrder, entry.claim_id, 1)],
    // Where nothing needs a look, a warning sign would read as a warning.
    ...(ctx.inspectionOrder?.length ? [[FAILURE_MARK + " " + t("Next needing inspection"), "lp-next-inspection",
      nextInspection(ctx.inspectionOrder, entry.claim_id)]] : []),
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
  details.append(el("summary", null, t("Verification details")));
  // A figure claim states `\ref{fig:...}`: it reads as the figure's name.
  const stated = figure ? el("code", null, figureName(figure)) : present(entry.stated_value) ? shown(entry.stated_value) : absent(t("not stated"));
  row(t("Stated value"), stated);
  if (source.value_reported) {
    const differs = present(entry.stated_value) && !same(source.value, entry.stated_value);
    const dd = row(t("Source value"), shown(source.value),
      differs ? el("strong", null, " ≠ " + t("differs from the stated value")) : "");
    if (differs) dd.className = "lp-value-differs";
  } else {
    row(t("Source value"), absent(t("not reported by the evidence provider")));
  }
  row(t("Source"), source.file ? fileNameElement(document, source.file, sourceLinks) : absent(t("none linked")));
  const place = placeText(source.locator);
  row(t("Locator"), place ? code(place) : absent(t("none")));
  const where = entry.location || {};
  if (where.file) row(t("In the text"), code(where.file + (where.line ? ":" + where.line : "")));
  const verdict = entry.provider_status;
  if (verdict?.name) {
    row(t("Provider verdict"), code(verdict.name + (present(verdict.code) ? " (" + verdict.code + ")" : "")));
  }
  return list;
}

function broke(entry) {
  const failing = entry.failing_nodes || [];
  const box = el("div", "lp-claim-evidence-broke");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", t("Where the evidence broke"));
  box.append(el("p", null, t("Where the evidence broke") + ":"));
  const list = el("ul", "lp-failing-nodes");
  for (const node of failing) {
    const item = el("li");
    item.dataset.failure = node.failure || "";
    const name = String(node.label ?? "").split("/").filter(Boolean).pop() || node.label;
    const file = el("code", null, name);
    file.title = node.label;
    item.append(el("span", "lp-failure-badge", FAILURE_MARK + " " + t(node.failure_label || node.failure || "")),
      " ", file, node.detail ? " — " + plainText(node.detail) : "");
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
      if (node.external) item.append(" (" + t("external") + ")");
      if (node.failure) item.append(el("span", "lp-failure-badge", " " + FAILURE_MARK + " " + node.failure.kind));
      list.append(item);
    }
    box.append(list);
  }
  return box.childElementCount ? box : null;
}

/** Prose without the `|code|` fragments some providers write. */
export function plainText(text) {
  return String(text ?? "").replace(/\|([^|\n]+)\|/g, "$1").replace(/\s+/g, " ").trim();
}

/** "✓ Supported: matches the recorded run" -- the verdict as one sentence. */
export function verdictText(entry, node) {
  const label = String(entry.label ?? entry.state ?? "").trim();
  const sentence = label ? t(label[0].toUpperCase() + label.slice(1).toLowerCase(), {}, node) : "";
  // The provider's reason is English; its verification line says it in the reader's language.
  if (readerLanguage(node) === "ja" && entry.verification?.label?.ja) {
    return [entry.symbol, sentence].filter(Boolean).join(" ");
  }
  const reason = plainText(entry.reason);
  return [entry.symbol, sentence + (reason ? ": " + reason : "")].filter(Boolean).join(" ");
}

/**
 * Append the assessment of packet *entry* to *pane*: the verdict as one
 * sentence, the source file's name, where the evidence broke and the claim
 * navigation. The rest (stated vs source, locator, provider codes, checks)
 * goes into *ctx.more*, the claim's one collapsed "Details".
 * ctx: {readingOrder, inspectionOrder, navigate(id), sourceLinks, figure, scope, more}.
 */
export function renderEvidenceSummary(pane, entry, ctx) {
  const box = el("section", "lp-evidence-summary");
  box.setAttribute("aria-label", t("Evidence assessment"));
  // What the paper was made with. Where that is no longer known to hold, it is said as
  // the past and in no colour: the present state stands above it (present.js).
  const holds = ctx.holds !== false || entry.state !== "supported";
  const state = el("p", "lp-claim-status lp-evidence-state", holds ? verdictText(entry, pane)
    : t("When the paper was made: {verdict}", { verdict: verdictText({ ...entry, symbol: "" }, pane) }, pane));
  state.dataset.status = holds ? entry.state : "recorded";
  box.append(state);
  // The provider's honest verdict with the level it reached, when it gives one.
  const verdict = verificationLine(entry, pane);
  if (verdict) {
    if (!holds) verdict.dataset.status = "recorded";
    box.append(verdict);
  }
  // How far the check reaches (check-scope.js): up to the value, not the sentence.
  if (ctx.scope) box.append(el("p", "lp-check-scope", ctx.scope));
  const file = entry.source?.file;
  if (file) {
    const source = el("p", "lp-claim-source", t("Source: "));
    source.append(fileNameElement(document, file, ctx.sourceLinks));
    box.append(source);
  }
  if (entry.failing_nodes?.length) box.append(broke(entry));
  box.append(navigation(entry, ctx));
  pane.append(box);

  const more = ctx.more;
  if (more) {
    more.append(el("p", "lp-claim-position", positionText(ctx.readingOrder, ctx.inspectionOrder, entry.claim_id, t)));
    // A figure claim states `\ref{fig:...}`; the reader quotes its caption instead.
    const quoted = ctx.figure?.caption ?? (ctx.figure ? null : entry.stated_text);
    if (quoted) {
      const quote = el("p", "lp-claim-quote");
      quote.append(el("q", null, plainText(quoted)));
      more.append(quote);
    }
    more.append(el("h4", null, t("Stated vs source")), values(entry, ctx.sourceLinks, ctx.figure));
    if (Array.isArray(entry.details) && entry.details.length) {
      const checks = el("ul", "lp-claim-checks");
      checks.setAttribute("aria-label", t("Provider checks"));
      for (const detail of entry.details) checks.append(el("li", null, plainText(format(detail))));
      more.append(el("h4", null, t("Checks")), checks);
    }
  }
  return box;
}

/** Append the minimal graph's runs and files (or why there is no graph) to *container*. */
export function renderGraphNodes(container, entry) {
  const nodes = nodeList(entry.graph);
  const box = el("section", "lp-graph-nodes");
  box.setAttribute("aria-label", t("Evidence graph nodes"));
  box.append(el("h4", null, t("Runs and files in the minimal graph")));
  if (nodes) box.append(nodes);
  else if (entry.graph_error) box.append(el("p", "lp-claim-dag-empty", t("No evidence graph: {reason}", { reason: plainText(entry.graph_error) })));
  else return null;
  container.append(box);
  return box;
}
