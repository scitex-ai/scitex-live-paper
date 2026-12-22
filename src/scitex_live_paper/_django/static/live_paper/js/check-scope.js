import { claimKind } from "./claim-summary.js";
import { t } from "./i18n.js";

// How far a passed check reaches: up to the value (or the figure), never to
// what the sentence concludes from it. Vanilla ES module.

const SCOPE = {
  sentence: "The evidence behind this sentence was checked. What it concludes is up to the authors.",
  figure: "Checked up to this figure. What the text concludes from it is up to the authors.",
  value: "Checked up to this value. What the sentence concludes is up to the authors.",
};

/** Whether the registry or the evidence report marks the claim as the author's interpretation. */
export function isAuthorInterpretation(claim, entry) {
  const relation = entry?.evidence_relation ?? claim?.extras?.evidence_relation ??
    claim?.extras?.metadata?.evidence_relation;
  return relation === "author_interpretation";
}

/** The scope of a supported claim's check, or null (not passed, or nothing to add). */
export function scopeText(claim, entry) {
  if (entry?.state !== "supported") return null;
  const verdict = entry.verification?.verdict;
  if (verdict && verdict !== "verified") return null;
  if (isAuthorInterpretation(claim, entry)) return null; // the pane says so itself
  const type = String(claim?.claim_type ?? "").toLowerCase();
  if (type === "citation") return null;
  return t(SCOPE[claimKind(claim)] ?? SCOPE.value); // the reader root's language: the pane is not attached yet
}
