/**
 * The ONE present state of every number, as the server says it (evidence/_present.py).
 *
 * Nothing is decided here. `api/claims` gives each claim a first state that is
 * never green (`present`: "checking"), and `api/live-status` replaces it with
 * what the files on the claim's whole path say now. The banner, the counts, the
 * tabs, the rows, the marks on the PDF, the selected claim's pane and the ticks
 * of its chain all read what is kept here, so no two of them can disagree.
 *
 *   group      colour of the state: verified, suspect, failed, exception,
 *              changed, and the neutral checking, recorded, unchecked
 *   say        the state as a sentence, {en, ja}
 *
 * Vanilla ES module; every value from the data is inserted as text.
 */
import { readerLanguage, t } from "./i18n.js";

/** Not green and not a warning: nothing was found, because nothing was read. */
export const NEUTRAL = ["checking", "recorded", "unchecked"];

const GROUPS = new Set(["verified", "suspect", "failed", "exception", "changed", ...NEUTRAL]);

const NAMES = {
  verified: "Verified", suspect: "Suspect", failed: "Failed", exception: "Exception",
  changed: "Changed since the record", checking: "Checking…", recorded: "As of the record",
  unchecked: "Not checked",
};
export const ICONS = {
  verified: "✓", suspect: "?", failed: "✗", exception: "–", changed: "✗",
  checking: "…", recorded: "○", unchecked: "○", step: "",
};

/** Each file's state now, by the key its graph node carries (api/dag `file_key`); null before the first answer. */
let files = null;
/** Each claim's present state, by its id. */
let states = new Map();

/** What stands in when no check answered: the record, and no more. */
const RECORDED = {
  state: "as_recorded", group: "recorded", files: [],
  say: { en: "As of the record: the files behind it were not read again.",
    ja: "記録したときの状態です。根拠のファイルは、いまは確認していません。" },
};

/** Know each claim by its first state (api/claims), before any check has answered. */
export function startPresent(claims) {
  states = new Map((claims ?? []).map((claim) => [claim.claim_id, claim.present]));
}

/**
 * Keep what the server says of each claim on the claim itself. Without an
 * answer (*status* null) nothing goes on "checking": it is as of the record.
 */
export function applyPresent(claims, status) {
  const answers = new Map((status?.claims ?? []).map((entry) => [entry.claim_id, entry]));
  files = status?.files ?? files ?? {};
  for (const claim of claims ?? []) {
    const answer = answers.get(claim.claim_id);
    if (answer?.present) claim.present = answer.present;
    else if (status || claim.present?.group === "checking") claim.present = { ...RECORDED, as_of: claim.present?.as_of };
  }
  startPresent(claims);
}

/** The claim's group; the neutral "recorded" where the server said nothing. */
export function presentGroup(claim) {
  const group = claim?.present?.group;
  return GROUPS.has(group) ? group : "recorded";
}

/** The group of the claim named *id* (a number a sentence rests on), or null when it is none. */
export function groupOf(id) {
  return states.has(id) ? presentGroup({ present: states.get(id) }) : null;
}

/** "verified", "changed", "checking", "unchecked" or "recorded" for a file of the chain. */
export function fileGroup(key) {
  if (files === null) return "checking";
  const state = key ? files[key]?.state : null;
  return { unchanged: "verified", changed: "changed", checking: "checking", not_checked: "unchecked" }[state] ?? "recorded";
}

/** The state's short name in the reader's language. */
export function groupName(group, node) {
  return t(NAMES[group] ?? NAMES.recorded, {}, node);
}

/** The state as a sentence in the reader's language. */
export function presentSentence(claim, node) {
  const say = claim?.present?.say ?? RECORDED.say;
  return say[readerLanguage(node)] ?? say.en ?? "";
}

/** For the authors, where the files were not there to be read. */
export function authorHint(node) {
  return t("For the authors: build the paper again with the present version, or add the files, and it can be checked.", {}, node);
}

/** The first line of the selected claim's pane: what holds now. */
export function presentElement(claim, node) {
  const group = presentGroup(claim);
  const line = document.createElement("p");
  line.className = "lp-present";
  line.dataset.group = group;
  line.setAttribute("role", "status");
  const icon = document.createElement("span");
  icon.className = "lp-present-icon";
  icon.setAttribute("aria-hidden", "true");
  icon.textContent = ICONS[group];
  const words = document.createElement("span");
  const name = document.createElement("strong");
  name.textContent = groupName(group, node);
  // The sentences of what was not checked say the state themselves.
  if (!NEUTRAL.includes(group)) words.append(name, " ");
  words.append(presentSentence(claim, node));
  if ((group === "recorded" || group === "unchecked") && !claim?.present?.not_published) {
    const hint = document.createElement("small");
    hint.textContent = authorHint(node);
    words.append(" ", hint);
  }
  // The paper's own copy holds, the project's file has moved on: said beside the number, too.
  const newer = claim?.present?.newer;
  if (newer) {
    const note = document.createElement("small");
    note.className = "lp-present-newer";
    note.textContent = newer[readerLanguage(node)] ?? newer.en;
    words.append(" ", note);
  }
  line.append(icon, words);
  return line;
}
