import { readerLanguage, t } from "./i18n.js";
import { localStamp } from "./local-time.js";

// A claim's honest verdict from its evidence provider (review packet entry
// `verification`, the provider's verification levels), for the claim chip and
// the selected claim's pane. Three verdicts, never two:
//   verified      proven at level N (1 link, 2 value re-read, 3 re-run, 4 rebuild)
//   unverifiable  the link cannot be proven -- NOT a pass and NOT "wrong"
//   contradicted  the result does not match
// A level is shown by its name (LEVEL_NAMES), never by its number.
// Without a block the reader keeps the contract `state` (claims-sidebar.js).
// Vanilla ES module.

/** What agreed at levels 1-4: the names a reader sees instead of a number. */
const LEVEL_NAMES = ["Record match", "Source match", "Re-run match", "Clean-room match"];

/** Level *n*'s name in the reader's language; "Verified" for a level without one. */
export function levelName(n, node) {
  return t(LEVEL_NAMES[n - 1] ?? "Verified", {}, node);
}

/** {status, text, title} for a chip, or null when the entry has no usable block. */
export function verificationChip(entry, node) {
  // A step declared by hand and not re-run: "verified" would say more than was checked.
  if (entry?.state === "declared_exception") return null;
  const block = entry?.verification;
  const verdict = block?.verdict;
  if (!["verified", "unverifiable", "contradicted"].includes(verdict)) return null;
  const level = Number.isInteger(block.achieved_level) ? block.achieved_level : 0;
  const text = verdict === "verified"
    ? levelName(level, node)
    : verdict === "contradicted" ? t("Does not match", {}, node) : t("Link not provable", {}, node);
  return { status: `verification-${verdict}`, text, title: verificationSentence(block, node) };
}

/**
 * The verdict as one sentence in the reader's language: a passed check by its
 * level's name and the provider's reason, any other by the provider's label.
 */
export function verificationSentence(block, node) {
  const lang = readerLanguage(node);
  const reason = block?.reason?.[lang] ?? block?.reason?.en ?? "";
  const level = Number.isInteger(block?.achieved_level) ? block.achieved_level : 0;
  const own = block?.label?.[lang];
  if (own && block?.verdict !== "verified") return own;
  if (block?.verdict === "verified") {
    return levelName(level, node) + (reason ? `: ${reason}` : "");
  }
  if (block?.verdict === "contradicted") {
    return t("The result does not match{reason}", { reason: reason ? ` (${reason})` : "" }, node);
  }
  return t("The link cannot be proven{reason}; the result may still be right",
    { reason: reason ? ` (${reason})` : "" }, node);
}

/** The verdict line for the selected claim's pane, or null without a block. */
export function verificationLine(entry, node) {
  const chip = verificationChip(entry, node);
  if (!chip) return null;
  const line = document.createElement("p");
  // Not .lp-claim-status: that is the list's chip, placed in the row's grid.
  line.className = "lp-verification-line";
  line.dataset.status = chip.status;
  line.textContent = chip.title;
  const when = entry.verification.checked_at;
  if (when) line.title = localStamp(when);
  return line;
}
