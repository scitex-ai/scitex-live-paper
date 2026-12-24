// A claim's evidence as a readable chain for the pane (api/dag `chain`): the
// claim, then the output it comes from, the run that wrote it, and that run's
// inputs -- one row each, as text at the page's own size, nested from the
// claim back. The provider's drawing stays on the full graph page.
//
// Every row is a `button.lp-graph-node` with the node's id and index, so the
// pane's selection and source previews (evidence-graph.js) work as on the
// drawing. Sibling files the provider stacked (`drawing.stacks`), or that
// share a folder and an extension, are one row ("config/*.yaml (2)") that
// opens in place on a tap, Enter or Space and closes again (or on Esc); open
// rows stay open while the page is open. Vanilla ES module.

import { t } from "./i18n.js";
import { fileGroup, groupOf, ICONS } from "./present.js";

const ORDER = { claim: 0, output: 1, process: 2, input: 3 };
const KIND = { claim: "claim", output: "output", process: "run", input: "input" };
/** Sibling rows shown before a "more" row, and the smallest auto-grouped stack. */
const SHOWN = 8;
const GROUP = 3;
/** A stack shows the state that needs the most attention; green only when every file is. */
const WORST = ["failed", "changed", "checking", "unchecked", "recorded", "suspect", "exception", "verified", "step"];
/** Which stacks are open, per claim, for the page's life. */
const openStacks = new Map();

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function baseName(path) {
  return String(path ?? "").split("/").filter(Boolean).pop() || String(path ?? "");
}

/** A node's state NOW (present.js): a file's own, a number's own. A failure the provider
 * recorded when the paper was made stays one. */
function nodeState(node, claimId) {
  if (node.kind === "claim") {
    const now = groupOf(node.label) ?? (node.starts ? groupOf(claimId) : null) ?? "recorded";
    return node.state === "not_supported" && now !== "changed" ? "failed" : now;
  }
  // A run that names no script: no file, so there is nothing to say of it now.
  if (!node.file_key && !node.failure) return "step";
  const now = fileGroup(node.file_key);
  return node.failure && now !== "changed" ? (now === "unchecked" ? now : "failed") : now;
}

const WORD = {
  verified: "unchanged since the record", changed: "changed since the record", failed: "failed", suspect: "not confirmed",
  exception: "outside the check", checking: "being checked", recorded: "as of the record", unchecked: "not checked",
  step: "a step: the record names no file for it",
};
const NAME = { claim: "Claim", output: "Output", process: "Run", input: "Input" };

/**
 * Build the chain for api/dag `body`. Returns `{ root, buttons }` (buttons:
 * one per node row, as LivePaperGraphFigure.build returns them), or null when
 * the body has no chain.
 */
export function buildChain(body, { stateKey } = {}) {
  const chain = body?.chain;
  if (!chain || !Array.isArray(chain.nodes) || !chain.nodes.length) return null;
  const nodes = new Map(chain.nodes.map((node) => [node.id, node]));
  const sources = new Map();
  for (const { source, target } of chain.edges || []) {
    if (!nodes.has(source) || !nodes.has(target)) continue;
    if (!sources.has(target)) sources.set(target, []);
    sources.get(target).push(source);
  }
  const stackOf = new Map();
  for (const stack of body.drawing?.stacks || []) {
    for (const member of stack.members || []) stackOf.set(member, stack.id);
  }
  const opened = openStacks.get(stateKey) ?? new Set();
  openStacks.set(stateKey, opened);
  const buttons = [];
  const shown = new Set();
  const toggles = [];

  function row(node) {
    const state = nodeState(node, stateKey);
    const button = el("button", "lp-graph-node lp-chain-row");
    button.type = "button";
    button.dataset.nodeId = node.id;
    button.dataset.nodeIndex = String(node.index);
    button.dataset.state = state;
    button.setAttribute("aria-pressed", "false");
    const path = node.kind === "process" && node.file ? node.file : node.label;
    // A step may be named in words ("a / b"): only what reads as a path is shortened.
    const words = state === "step" && /\s/.test(String(path ?? ""));
    const name = node.kind === "claim" ? (node.label ?? "claim") : words ? String(path) : baseName(path);
    button.title = path ?? "";
    button.setAttribute("aria-label", `${t(NAME[node.kind] ?? node.kind)} ${path ?? name}, ${t(WORD[state])}`
      + (node.failure_label ? ` (${t(node.failure_label)})` : ""));
    button.append(
      el("span", "lp-chain-icon", ICONS[state]),
      el("span", "lp-chain-kind", t(KIND[node.kind] ?? node.kind)),
      el("span", "lp-chain-name", name),
    );
    const detail = [node.failure_label && t(node.failure_label), node.detail,
      state !== "verified" && !node.failure_label && node.kind !== "claim" && t(WORD[state])].filter(Boolean);
    if (detail.length) button.append(el("span", "lp-chain-detail", detail.join(" — ")));
    buttons.push(button);
    return button;
  }

  /** Children rows of `id`: what it rests on, stacked and capped. */
  function children(id) {
    const ids = [...new Set(sources.get(id) || [])]
      .map((source) => nodes.get(source))
      .sort((a, b) => (ORDER[a.kind] ?? 9) - (ORDER[b.kind] ?? 9)
        || String(a.label).localeCompare(String(b.label), undefined, { numeric: true }));
    const list = el("ul", "lp-chain-children");
    list.setAttribute("role", "group");
    const groups = [];
    const group = window.LivePaperGraphFigure?.groupSiblings;
    if (!stackOf.size && group) {
      // No provider drawing to follow: the reader's own grouping, as the
      // graph it draws (graph-layout.js).
      for (const g of group(ids.map((n) => ({ id: n.id, kind: n.kind, text: String(n.label) })), SHOWN)) {
        const members = g.members.map((member) => nodes.get(member));
        groups.push(g.label ? { stack: g.label, members } : members[0]);
      }
    } else {
      const byStack = new Map();
      for (const node of ids) {
        const key = stackOf.get(node.id) ?? autoStack(node, ids);
        if (!key) { groups.push(node); continue; }
        if (!byStack.has(key)) {
          byStack.set(key, []);
          groups.push({ stack: key, members: byStack.get(key) });
        }
        byStack.get(key).push(node);
      }
    }
    // A stack of one (the only member on the claim's path) is a plain row.
    const items = groups.flatMap((group) => !group.stack ? [item(group)]
      : group.members.length > 1 ? [stackItem(group.stack, group.members)] : group.members.map(item));
    items.slice(0, SHOWN).forEach((entry) => list.append(entry));
    if (items.length > SHOWN) list.append(moreItem(items.slice(SHOWN)));
    return items.length ? list : null;
  }

  /** "dir/*.ext" for an input sharing its folder and extension with GROUP or more siblings. */
  function autoStack(node, siblings) {
    if (node.kind !== "input") return null;
    const key = pattern(node.label);
    if (!key) return null;
    return siblings.filter((other) => other.kind === "input" && pattern(other.label) === key).length >= GROUP
      ? key : null;
  }

  function item(node) {
    const li = el("li", "lp-chain-item");
    li.setAttribute("role", "treeitem");
    li.append(row(node));
    if (shown.has(node.id)) {
      li.append(el("span", "lp-chain-again", t("shown above")));
      return li;
    }
    shown.add(node.id);
    const below = children(node.id);
    if (below) li.append(below);
    return li;
  }

  function stackItem(key, members) {
    const li = el("li", "lp-chain-item lp-chain-stack-item");
    li.setAttribute("role", "treeitem");
    const states = members.map((node) => nodeState(node, stateKey));
    const state = WORST.find((name) => states.includes(name)) ?? "recorded";
    const toggle = el("button", "lp-chain-row lp-chain-stack");
    toggle.type = "button";
    toggle.dataset.state = state;
    toggle.dataset.stack = key;
    const label = /[*?]/.test(key) ? key : pattern(members[0]?.label) ?? key;
    toggle.title = label;
    const chevron = el("span", "lp-chain-chevron", "▸");
    chevron.setAttribute("aria-hidden", "true");
    toggle.append(
      el("span", "lp-chain-icon", ICONS[state]),
      el("span", "lp-chain-kind", t("inputs")),
      el("span", "lp-chain-name", `${shortPath(label)} (${members.length})`),
      chevron,
    );
    const list = el("ul", "lp-chain-children");
    list.setAttribute("role", "group");
    for (const node of members) list.append(item(node));
    const set = (open) => {
      list.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      li.setAttribute("aria-expanded", String(open));
      if (open) opened.add(key); else opened.delete(key);
    };
    set(opened.has(key));
    toggle.addEventListener("click", () => set(list.hidden));
    li.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !list.hidden) {
        event.preventDefault();
        set(false);
        toggle.focus();
      }
    });
    toggles.push(set);
    li.append(toggle, list);
    return li;
  }

  function moreItem(rest) {
    const li = el("li", "lp-chain-item");
    const toggle = el("button", "lp-chain-row lp-chain-more");
    toggle.type = "button";
    toggle.append(el("span", "lp-chain-name", t("{n} more", { n: rest.length })));
    toggle.addEventListener("click", () => {
      li.replaceWith(...rest);
    }, { once: true });
    li.append(toggle);
    return li;
  }

  const root = el("ul", "lp-chain");
  root.setAttribute("role", "tree");
  root.setAttribute("aria-label", t("Evidence chain"));
  // The claim itself: what it rests on hangs below it, once.
  const starts = chain.nodes.filter((node) => !(chain.edges || []).some((edge) => edge.source === node.id));
  for (const node of starts) node.starts = true;
  if (starts.some((node) => node.kind === "claim")) {
    starts.splice(0, starts.length, ...starts.filter((node) => node.kind === "claim"));
  }
  for (const node of starts) root.append(item(node));
  // The figure's "Expand all stacks" / "Collapse all" apply here too.
  root.addEventListener("lp-graph-stacks", (event) => {
    for (const set of toggles) set(Boolean(event.detail?.expanded));
  });
  root.dataset.stacks = String(toggles.length);
  return { root, buttons };
}

/** A long path as its last three parts ("…/units/full-0/*.json"); the row's title has it whole. */
function shortPath(path) {
  const parts = String(path).split("/").filter(Boolean);
  return parts.length > 3 ? "…/" + parts.slice(-3).join("/") : String(path);
}

/** "dir/*.ext" for a path, or null for a path without a folder or extension. */
function pattern(path) {
  const match = /^(.*\/)?[^/]+(\.[A-Za-z0-9]+)$/.exec(String(path ?? ""));
  return match ? `${match[1] ?? ""}*${match[2]}` : null;
}
