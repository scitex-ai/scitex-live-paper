import { readerLanguage, t } from "./i18n.js";

// A claim's honest verdict from its evidence provider (review packet entry
// `verification`, the provider's verification levels), for the claim chip and
// the selected claim's pane. Three verdicts, never two:
//   verified      proven at level N (1 link, 2 value re-read, 3 re-run, 4 rebuild)
//   unverifiable  the link cannot be proven -- NOT a pass and NOT "wrong"
//   contradicted  the result does not match
// Without a block the reader keeps the contract `state` (claims-sidebar.js).
// Vanilla ES module.

/** {status, text, title} for a chip, or null when the entry has no usable block. */
export function verificationChip(entry, node) {
  const block = entry?.verification;
  const verdict = block?.verdict;
  if (!["verified", "unverifiable", "contradicted"].includes(verdict)) return null;
  const level = Number.isInteger(block.achieved_level) ? block.achieved_level : 0;
  const text = verdict === "verified"
    ? t("Verified (level {n})", { n: level }, node)
    : verdict === "contradicted" ? t("Does not match", {}, node) : t("Link not provable", {}, node);
  return { status: `verification-${verdict}`, text, title: verificationSentence(block, node) };
}

/** The verdict as one sentence in the reader's language (the provider's label first). */
export function verificationSentence(block, node) {
  const lang = readerLanguage(node);
  const own = block?.label?.[lang];
  if (own) return own;
  const reason = block?.reason?.[lang] ?? block?.reason?.en ?? "";
  const level = Number.isInteger(block?.achieved_level) ? block.achieved_level : 0;
  if (block?.verdict === "verified") {
    return t("Verified at level {n}{reason}", { n: level, reason: reason ? `: ${reason}` : "" }, node);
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
  if (when) line.title = when;
  return line;
}
