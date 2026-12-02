// Claim order, navigation and deep links for the reader. Vanilla ES module,
// no imports and no DOM, so the rules are testable on their own.
//
// The evidence provider's review packet (`review.json`) decides each claim's
// state. Two orders matter:
//   - reading order: where a claim sits in the manuscript (PDF page, then
//     top to bottom, then left to right; claims without a PDF anchor follow
//     in registry order);
//   - inspection order: the packet's needs-inspection list (not supported,
//     not checkable, no evidence graph).

/** Evidence states, needing inspection first (the packet's order). */
export const STATE_ORDER = ["not_supported", "not_checkable", "no_evidence_graph", "supported"];

/** `claim_id -> packet entry` for every claim the provider assessed. */
export function evidenceIndex(packet) {
  const index = new Map();
  for (const entry of [...(packet?.needs_inspection ?? []), ...(packet?.supported ?? [])]) {
    if (entry && typeof entry.claim_id === "string") index.set(entry.claim_id, entry);
  }
  return index;
}

/** Claim ids needing inspection, in the packet's order. */
export function inspectionOrder(packet) {
  return (packet?.needs_inspection ?? []).map((entry) => entry.claim_id);
}

function anchorOf(claim) {
  const anchor = claim?.anchor ?? claim?.extras?.anchor;
  if (!Number.isInteger(anchor?.page) || !Array.isArray(anchor.bbox) || anchor.bbox.length !== 4 ||
      !anchor.bbox.every(Number.isFinite)) return null;
  return anchor;
}

/**
 * Claim ids in reading order. PDF boxes are `[x0, y0, x1, y1]` in
 * bottom-left PDF units, so a higher top edge (y1) reads first.
 */
export function readingOrder(claims) {
  const placed = claims.map((claim, position) => ({ claim, position, anchor: anchorOf(claim) }));
  placed.sort((a, b) => {
    if (!a.anchor || !b.anchor) return (a.anchor ? 0 : 1) - (b.anchor ? 0 : 1) || a.position - b.position;
    return a.anchor.page - b.anchor.page || b.anchor.bbox[3] - a.anchor.bbox[3] ||
      a.anchor.bbox[0] - b.anchor.bbox[0] || a.position - b.position;
  });
  return placed.map((item) => item.claim.claim_id);
}

/**
 * The claims list order: needing inspection first (by state, then reading
 * order), then supported, then claims the provider did not assess.
 */
export function listOrder(claims, index) {
  const reading = new Map(readingOrder(claims).map((id, at) => [id, at]));
  const rank = (claim) => {
    const state = index.get(claim.claim_id)?.state;
    const at = STATE_ORDER.indexOf(state);
    return at < 0 ? STATE_ORDER.length : at;
  };
  return [...claims].sort((a, b) => rank(a) - rank(b) || reading.get(a.claim_id) - reading.get(b.claim_id));
}

/** The id *delta* steps from *id* in *order*, or null past either end. */
export function step(order, id, delta) {
  if (!order.length) return null;
  const at = order.indexOf(id);
  if (at < 0) return delta > 0 ? order[0] : order[order.length - 1];
  const next = at + delta;
  return next >= 0 && next < order.length ? order[next] : null;
}

/** The next claim needing inspection after *id* (wrapping), or null if none other. */
export function nextInspection(order, id) {
  if (!order.length) return null;
  const next = order[(order.indexOf(id) + 1) % order.length];
  return next === id ? null : next;
}

/** "Claim 7 of 74 in reading order · 2 of 5 needing inspection". */
export function positionText(readingIds, inspectionIds, id) {
  const reading = readingIds.indexOf(id);
  const inspection = inspectionIds.indexOf(id);
  const where = reading < 0 ? "Not in the claim list" : `Claim ${reading + 1} of ${readingIds.length} in reading order`;
  const need = inspection >= 0
    ? `${inspection + 1} of ${inspectionIds.length} needing inspection`
    : `${inspectionIds.length} need inspection`;
  return `${where} · ${need}`;
}

/** The URL fragment of a claim deep link. */
export function claimHash(id) {
  return "#claim-" + encodeURIComponent(id);
}

/** The claim a `#claim-<id>` fragment names, if it is one of *ids*. */
export function claimIdFromHash(hash, ids) {
  if (typeof hash !== "string" || !hash.startsWith("#claim-")) return null;
  let id = hash.slice(7);
  try {
    id = decodeURIComponent(id);
  } catch { /* A malformed escape is taken literally. */ }
  return ids.includes(id) ? id : null;
}
