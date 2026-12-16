/**
 * The claim summary above the reader: how many claims are in each of the
 * Key's four states, and how many of each kind. Vanilla ES module; every
 * value from the data is inserted as text.
 *
 *   93 claims · 12 citations
 *   Verified (93/93)  Suspect (0/93)  Failed (0/93)  Exception (0/93)
 *   Values 68 · Statistics 25
 *
 * Citations are their own kind of claim (the source is the cited work): the
 * totals line names them, the four states and the kinds count claims only,
 * and the Citations tab carries their own verified/total.
 *
 * The four states are the bundle's legend groups (claims.json
 * `legend.statuses`, the toolbar Key), coloured with the same `--lp-group-*`
 * the PDF marks use (claim-legend.js). A claim's group is the one its registry
 * resolved (`display_group`), else the registry's status -> group map
 * (`display_groups`), else the reader's own map (markMeaning, which css/claim-marks.css mirrors).
 * The PDF marks take the same group (pdf-viewer.js toOverlay), so a count and
 * the colour of the marks it counts always agree.
 */
import { t } from "./i18n.js";

/** The Key's four states, in the order the Key lists them. */
export const GROUPS = ["verified", "suspect", "failed", "exception"];

/** The legend group a claim status is coloured as (css/claim-marks.css, the toolbar key). */
export function markMeaning(status) {
  if (status === "verified" || status === "frozen") return "verified";
  if (["mismatch", "missing", "failed"].includes(status)) return "failed";
  if (status === "exception") return "exception";
  return "suspect";
}

/** Claim kinds, in the order the claim-type tabs list them. */
export const KINDS = [
  ["sentence", "Sentences"],
  ["value", "Values"],
  ["statistic", "Statistics"],
  ["table", "Tables"],
  ["figure", "Figures"],
];
const KIND_NAMES = new Set(KINDS.map(([kind]) => kind));

function normalize(text) {
  return String(text ?? "").normalize("NFKC").toLowerCase().trim();
}

/** The Key state a claim is shown in. `displayGroups` is the legend's status -> group map. */
export function claimGroup(claim, displayGroups = {}) {
  const own = claim?.extras?.display_group ?? claim?.display_group;
  if (GROUPS.includes(own)) return own;
  const mapped = displayGroups?.[claim?.status];
  if (GROUPS.includes(mapped)) return mapped;
  return markMeaning(claim?.status);
}

/** The claim's kind (`claim_type`): one of KINDS, or "other". */
export function claimKind(claim) {
  const kind = normalize(claim?.claim_type);
  if (kind === "text") return "sentence";
  return KIND_NAMES.has(kind) ? kind : "other";
}

/** `{total, groups: {group: n}, kinds: [[kind, label, n]]}`; kinds only when present. */
export function summarizeClaims(claims, legend) {
  const list = Array.isArray(claims) ? claims : [];
  const groups = Object.fromEntries(GROUPS.map((group) => [group, 0]));
  const kinds = new Map();
  for (const claim of list) {
    groups[claimGroup(claim, legend?.display_groups)] += 1;
    const kind = claimKind(claim);
    kinds.set(kind, (kinds.get(kind) ?? 0) + 1);
  }
  const named = KINDS.filter(([kind]) => kinds.has(kind)).map(([kind, label]) => [kind, label, kinds.get(kind)]);
  if (kinds.has("other")) named.push(["other", "Other", kinds.get("other")]);
  return { total: list.length, groups, kinds: named };
}

/**
 * Verified and total claims per kind, for the claim-type tabs:
 * `{all: {verified, total}, kinds: {kind: {verified, total}}}`. "Verified" is
 * the Key's verified state (claimGroup), the grouping the summary uses.
 */
export function kindStats(claims, legend) {
  const list = Array.isArray(claims) ? claims : [];
  const all = { verified: 0, total: 0 };
  const kinds = {};
  for (const claim of list) {
    const kind = claimKind(claim);
    const entry = (kinds[kind] ??= { verified: 0, total: 0 });
    const verified = claimGroup(claim, legend?.display_groups) === "verified" ? 1 : 0;
    entry.total += 1;
    entry.verified += verified;
    all.total += 1;
    all.verified += verified;
  }
  return { all, kinds };
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/**
 * Verified and total citation claims: `{verified, total}`. Citations are their
 * own kind (claims API `citations.items`, from claims.json `citations`), so
 * they are never counted among the claims or in the four states above.
 */
export function citationStats(citations) {
  const items = Array.isArray(citations?.items) ? citations.items : [];
  return {
    verified: items.filter((item) => item?.status === "verified").length,
    total: items.length,
  };
}

function plural(count, word) {
  return t(count === 1 ? `{n} ${word}` : `{n} ${word}s`, { n: count });
}

/** "N claims · K citations" (citations only when there are some), in the reader's language. */
export function totalsText(claimCount, citationCount) {
  const parts = [plural(claimCount, "claim")];
  if (citationCount) parts.push(plural(citationCount, "citation"));
  return parts.join(" · ");
}

/**
 * The summary rows for `claims` (states, kinds) and the totals line
 * "N claims · K citations", or null when there are neither claims nor
 * citations. The four states count claims only.
 */
export function claimSummaryElement(claims, legend, citations) {
  const summary = summarizeClaims(claims, legend);
  const citationCount = citationStats(citations).total;
  if (!summary.total && !citationCount) return null;
  const box = el("div", "lp-claim-summary");
  const totals = el("p", "lp-claim-summary-totals", totalsText(summary.total, citationCount));
  totals.dataset.claims = String(summary.total);
  totals.dataset.citations = String(citationCount);
  if (citations?.summary) totals.title = citations.summary;
  if (!summary.total) {
    box.append(totals);
    return box;
  }
  const states = el("p", "lp-claim-summary-states");
  states.setAttribute("role", "group");
  states.setAttribute("aria-label", t("Claims by status"));
  const statuses = Array.isArray(legend?.statuses) ? legend.statuses : [];
  for (const group of GROUPS) {
    const count = summary.groups[group];
    const chip = el("span", "lp-claim-summary-state");
    chip.dataset.group = group;
    chip.dataset.count = String(count);
    const meaning = statuses.find((entry) => entry?.status === group)?.meaning;
    if (typeof meaning === "string" && meaning) chip.title = meaning;
    const swatch = el("span", "lp-claim-legend-swatch");
    swatch.setAttribute("aria-hidden", "true");
    const name = t(group.charAt(0).toUpperCase() + group.slice(1));
    chip.append(swatch, el("span", null, `${name} (${count}/${summary.total})`));
    states.append(chip);
  }
  const kinds = el("p", "lp-claim-summary-kinds");
  kinds.setAttribute("role", "group");
  kinds.setAttribute("aria-label", t("Claims by kind"));
  summary.kinds.forEach(([kind, label, count], index) => {
    if (index) kinds.append(" · ");
    const item = el("span", "lp-claim-summary-kind", `${t(label)} ${count}`);
    item.dataset.kind = kind;
    item.dataset.count = String(count);
    kinds.append(item);
  });
  box.append(totals, states, kinds);
  return box;
}
