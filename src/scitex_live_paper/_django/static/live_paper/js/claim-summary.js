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
 *
 * What a live check found (live-status.js) goes before the state stored when
 * the paper was made: a claim whose source has changed or gone since is
 * counted under "Source changed", never under Verified. That state is listed
 * only while a claim is in it. A claim only registered was never checked, so
 * a check that compared its number with the source decides for it, too; what
 * was found when the paper was made (a failure, an undeclared source) stays.
 * The headline of the live check and the row badges take the same answer
 * (liveState, claimGroup), so the three never contradict one another.
 */
import { readerLanguage, t } from "./i18n.js";

/** The Key's four states, in the order the Key lists them. */
export const GROUPS = ["verified", "suspect", "failed", "exception"];

/** The state of a claim whose source has changed, or gone, since the paper was made. */
export const CHANGED = "changed";

const BROKEN = new Set(["source_changed", "source_missing", "value_mismatch"]);

/**
 * Keep what the live check says of each claim on the claim itself, and mark the claims without a
 * live answer of their own (a sentence cites no file) that rest on a broken one, directly or
 * through others (`supports`: claim ids; its `cite:` and `file:` entries name no claim).
 */
export function applyLiveStatus(claims, status) {
  const live = new Map((status?.claims ?? []).map((entry) => [entry.claim_id, entry]));
  const list = claims ?? [];
  for (const claim of list) claim.live = live.get(claim.claim_id) ?? null;
  const shaken = new Set(list.filter((claim) => BROKEN.has(claim.live?.status)).map((claim) => claim.claim_id));
  const waiting = new Set(list.filter((claim) => !claim.live || claim.live.status === "unchecked"));
  for (const claim of list) claim.rests_on_broken = false;
  // Each round only adds claims, so a circle of supports ends too.
  for (let before = -1; before !== shaken.size;) {
    before = shaken.size;
    for (const claim of waiting) {
      const supports = claim.supports ?? claim.extras?.supports;
      if (!Array.isArray(supports) || !supports.some((id) => shaken.has(id))) continue;
      claim.rests_on_broken = true;
      shaken.add(claim.claim_id);
      waiting.delete(claim);
    }
  }
}

/** Whether nothing was found out about the claim yet: it is registered, and no more. */
function neverChecked(claim) {
  const status = claim?.extras?.resolved_status ?? claim?.resolved_status ?? claim?.status;
  return !status || status === "registered";
}

/** Whether the number was compared with its source: just now, or, where that is out of reach here, for this paper. */
function numberCompared(live) {
  if (live?.status === "verified") return live.checked === "value";
  return live?.status === "unchecked" && ["unavailable", "no_file"].includes(live.checked) && live.reported === "value";
}

/** The state the live check puts a claim in, or null where it leaves the stored one. */
function liveGroup(claim, stored) {
  const live = claim?.live;
  // A changed source does not show that a failure is gone.
  if (stored === "failed") return null;
  if (claim?.rests_on_broken && stored === "verified") return "suspect";
  if (live?.status === "source_changed" || live?.status === "source_missing") return CHANGED;
  if (live?.status === "value_mismatch") return "failed";
  // Its cited source was looked at and settled nothing. A source out of reach here, or a claim
  // citing none, puts nothing in doubt.
  if (live?.status === "unchecked" && live.cited_hash && !["unavailable", "no_file"].includes(live.checked) &&
      stored === "verified") return "suspect";
  if (stored === "suspect" && neverChecked(claim) && numberCompared(live)) return "verified";
  return null;
}

/**
 * What the headline says of a claim after a check (applyLiveStatus), in keeping with claimGroup:
 *   compared, unchanged           counted as verified: by its number, by its unchanged file only
 *   only_unchanged                the file is unchanged, the number was never compared
 *   unavailable, no_file, unrecorded   not looked at again here; the paper's own state holds
 *   failed, unconfirmed, exception     found when the paper was made, and not undone by the check
 *   unchecked                     the check could not tell
 */
export function liveState(claim, displayGroups = {}) {
  const live = claim?.live;
  const group = claimGroup(claim, displayGroups);
  if (live?.status === "verified") {
    if (group === "verified") return live.checked === "source" ? "unchanged" : "compared";
    if (group === "failed" || group === "exception") return group;
    return neverChecked(claim) ? "only_unchanged" : "unconfirmed";
  }
  if (live?.checked === "unavailable" || live?.checked === "no_file") return live.checked;
  return group === "verified" && !live?.cited_hash ? "unrecorded" : "unchecked";
}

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

/** The state a claim is shown in: the live check's (applyLiveStatus), else the stored one. */
export function claimGroup(claim, displayGroups = {}) {
  const stored = storedGroup(claim, displayGroups);
  return liveGroup(claim, stored) ?? stored;
}

/** The state that replaces the stored one now, or null while the stored one holds. */
export function changedGroup(claim, displayGroups = {}) {
  const stored = storedGroup(claim, displayGroups);
  const now = claimGroup(claim, displayGroups);
  return now === stored ? null : now;
}

/** The Key state the paper was made with. `displayGroups` is the legend's status -> group map. */
function storedGroup(claim, displayGroups) {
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
    const group = claimGroup(claim, legend?.display_groups);
    groups[group] = (groups[group] ?? 0) + 1;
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

/** The Key's line for each group (reader_workspace.html). */
const KEY = {
  verified: "Verified: matches its source",
  suspect: "Suspect: not confirmed yet (registered, or no registered source)",
  failed: "Failed: mismatch with, or missing, its source",
  exception: "Exception: declared outside the auto-verification chain",
};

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
  for (const group of summary.groups[CHANGED] ? [...GROUPS, CHANGED] : GROUPS) {
    const count = summary.groups[group];
    const chip = el("span", "lp-claim-summary-state");
    chip.dataset.group = group;
    chip.dataset.count = String(count);
    // The bundle words its meanings in English; a Japanese reader gets the Key's.
    const meaning = readerLanguage() === "ja" ? KEY[group] && t(KEY[group])
      : statuses.find((entry) => entry?.status === group)?.meaning;
    if (typeof meaning === "string" && meaning) chip.title = meaning;
    const swatch = el("span", "lp-claim-legend-swatch");
    swatch.setAttribute("aria-hidden", "true");
    const name = t(group === CHANGED ? "Source changed" : group.charAt(0).toUpperCase() + group.slice(1));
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
