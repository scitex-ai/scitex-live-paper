/**
 * Which registered claims belong to this version of the paper. The registry
 * keeps every claim a project registered; the claims API says of each whether it
 * still stands in the text (`in_text`: true, false, or null when that could not
 * be told; scitex_live_paper/_in_text.py). Only a claim known to be gone is left
 * out of the counts, and then shown apart, without a place and without a verdict.
 * Vanilla ES module; every value from the data is inserted as text.
 */
import { claimText, displayValue, withoutTags } from "./claim-order.js";
import { t } from "./i18n.js";

/** Known not to stand in this version of the text. */
export function isGone(claim) {
  return claim?.in_text === false;
}

/** The claims that are counted, listed and marked for this paper. */
export function claimsInText(claims) {
  return (claims ?? []).filter((claim) => !isGone(claim));
}

/** How many numbers (claims) the text has; null while the claims are not known. */
export function numbersInText(claimsPayload) {
  return Array.isArray(claimsPayload?.claims) ? claimsInText(claimsPayload.claims).length : null;
}

function counted(n, one, many) {
  return t(n === 1 ? one : many, { n });
}

function goneList(claims) {
  const details = document.createElement("details");
  details.className = "lp-claims-gone";
  details.dataset.count = String(claims.length);
  const summary = document.createElement("summary");
  summary.textContent = counted(claims.length,
    "{n} registered claim is not in this version of the text (not counted)",
    "{n} registered claims are not in this version of the text (not counted)");
  const list = document.createElement("ul");
  for (const claim of claims) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.claimId = claim.claim_id;
    const value = displayValue(claim.claim_value, claim.label) || claimText(claim) || claim.claim_id;
    const about = withoutTags(claim.label);
    button.textContent = about && about !== value ? `${value} · ${about}` : value;
    button.addEventListener("click", () => button.dispatchEvent(new CustomEvent(
      "live-paper:claim", { bubbles: true, detail: { id: claim.claim_id } })));
    item.append(button);
    list.append(item);
  }
  details.append(summary, list);
  return details;
}

/** The notes under the counts: claims gone from the text, and claims whose place is not known. */
export function inTextNotes(claims) {
  const gone = (claims ?? []).filter(isGone);
  // Only the API's own null: an older server does not say.
  const unknown = (claims ?? []).filter((claim) => claim?.in_text === null).length;
  const notes = [];
  if (gone.length) notes.push(goneList(gone));
  if (unknown) {
    const line = document.createElement("p");
    line.className = "lp-claims-unplaced";
    line.dataset.count = String(unknown);
    line.textContent = counted(unknown,
      "It could not be checked whether {n} claim stands in this version of the text.",
      "It could not be checked whether {n} claims stand in this version of the text.");
    notes.push(line);
  }
  if (!notes.length) return null;
  const box = document.createElement("div");
  box.className = "lp-in-text-notes";
  box.append(...notes);
  return box;
}
