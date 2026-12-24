/** Native claim and comment DTOs -> the rich PDF provider's overlays and
 * comments, per bundle PDF (manuscript / supplement). Split out of
 * pdf-viewer.js, which re-exports these names. */
import { anchorIn } from "./claim-overlays.js";
import { claimText } from "./claim-order.js";
import { claimKind, markMeaning } from "./claim-summary.js";
import { t } from "./i18n.js";
import { groupName, NEUTRAL, presentGroup } from "./present.js";

/** The claim's mark in *document* (the manuscript unless named), or null
 * when it is not printed there. */
export function toOverlay(claim, document = "manuscript") {
  const anchor = anchorIn(claim, document);
  if (!Number.isInteger(anchor?.page) || anchor.page < 1 ||
      !Array.isArray(anchor.bbox) || anchor.bbox.length !== 4 || !anchor.bbox.every(Number.isFinite)) return null;
  const figure = claim.claim_type === "figure" || claim.figure_id || claim.extras?.figure_id;
  // The one present state (present.js), as in the counts: a file that was read and
  // differs is marked in the colour of a failure, what was not checked in none.
  const present = presentGroup(claim);
  const group = NEUTRAL.includes(present) ? "neutral" : present;
  // The evidence behind a sentence is checked, not what the sentence concludes:
  // it never wears the verified colour (the writer's PDF does the same).
  const sentence = group === "verified" && claimKind(claim) === "sentence";
  return { id: claim.claim_id, document, page: anchor.page, bbox: figure ? barBox(anchor) : anchor.bbox,
    appearance: figure ? "region" : "highlight",
    label: t("Trace evidence for {claim} ({state})", { claim: claimText(claim) ?? claim.claim_id,
      state: sentence ? t("evidence verified") : groupName(present) }),
    status: sentence ? "sentence" : group === markMeaning(claim.status) ? claim.status : group,
    readonly: claim.readonly === true || claim.extras?.locked === true,
    target: { figureId: claim.figure_id ?? claim.extras?.figure_id ?? null } };
}
/**
 * One overlay for every place the claim is printed: its anchor, then each of
 * the anchors file's `occurrences` (a value printed in the text and again in a
 * table). All carry the claim's id, so they open, select and colour as one.
 */
export function toOverlays(claim, document = "manuscript") {
  const first = toOverlay(claim, document);
  if (!first) return [];
  const anchor = anchorIn(claim, document);
  const figure = first.appearance === "region";
  const seen = new Set([first.page + ":" + first.bbox.join(",")]);
  const overlays = [first];
  for (const place of Array.isArray(anchor.occurrences) ? anchor.occurrences : []) {
    if (!Number.isInteger(place?.page) || place.page < 1 || !Array.isArray(place.bbox) ||
        place.bbox.length !== 4 || !place.bbox.every(Number.isFinite)) continue;
    const bbox = figure ? barBox({ ...anchor, bbox: place.bbox }) : place.bbox;
    const key = place.page + ":" + bbox.join(",");
    if (seen.has(key)) continue;
    seen.add(key);
    overlays.push({ ...first, page: place.page, bbox });
  }
  return overlays;
}
/** A figure claim is marked by a bar on its left, drawn on the left edge of
 * its overlay (claim-marks.css, pdf-export.js). The overlay therefore starts
 * at the bar: at the anchors' `bar_x`, where the writer's PDF draws its own
 * bar just left of the text column, else a little left of the figure. The
 * rest of the box is the figure's, so the figure stays the hit area. */
export const BAR_GAP_PT = 4;
export function barBox(anchor) {
  const [x0, y0, x1, y1] = anchor.bbox;
  const bar = Number.isFinite(anchor.bar_x) ? Math.min(anchor.bar_x, x0) : x0 - BAR_GAP_PT;
  return [bar, y0, x1, y1];
}
export { markMeaning };
export function toComment(comment) {
  const { claim_id, ...region } = comment.target || {};
  return { id: comment.id, body: comment.body, author: comment.author,
    target: claim_id ? { overlayId: claim_id } : region };
}
/** A comment shows in *document*: a claim's wherever the claim is marked; a
 * page or region note in the document it was written on (the manuscript
 * unless its target names another). */
export function commentIn(comment, document) {
  const target = comment.target || {};
  return Boolean(target.claim_id) || (target.document ?? "manuscript") === document;
}
