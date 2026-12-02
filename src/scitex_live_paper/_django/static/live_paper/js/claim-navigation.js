import {
  claimHash,
  claimIdFromHash,
  evidenceIndex,
  inspectionOrder,
  listOrder,
  readingOrder,
} from "./claim-order.js";

// The provider's evidence for the reader's claims, and `#claim-<id>` deep
// links. Vanilla ES module.

/**
 * Evidence state per claim and the two navigation orders, for the claims
 * in the claim list (`api/claims`) assessed by the review packet.
 * `ordered` is the claims list order (needing inspection first).
 */
export function createClaimEvidence(claims, packet) {
  const known = new Set(claims.map((claim) => claim.claim_id));
  const evidence = {
    index: evidenceIndex(packet),
    reading: readingOrder(claims),
    inspection: [],
    ordered: claims,
    update(next) {
      const index = evidenceIndex(next);
      evidence.index.clear();
      for (const [id, entry] of index) evidence.index.set(id, entry);
      evidence.inspection = inspectionOrder(next).filter((id) => known.has(id));
      evidence.ordered = listOrder(claims, evidence.index);
    },
  };
  evidence.update(packet);
  return evidence;
}

/**
 * Keep `#claim-<id>` in step with the selected claim and open the claim a
 * fragment names (on load and when the fragment changes). `open(id)` shows
 * the claim; `record(id)` replaces the fragment without a history entry.
 */
export function bindClaimDeepLinks(ids, open) {
  const fromHash = () => {
    const id = claimIdFromHash(location.hash, ids);
    if (id !== null) open(id);
    return id;
  };
  window.addEventListener("hashchange", fromHash);
  return {
    openFromHash: fromHash,
    record(id) {
      if (claimIdFromHash(location.hash, ids) === id) return;
      history.replaceState(history.state, "", claimHash(id));
    },
  };
}
