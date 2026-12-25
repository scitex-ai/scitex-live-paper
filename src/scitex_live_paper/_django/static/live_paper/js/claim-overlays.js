// Claim overlays — PDF-space anchor regions over PDF.js pages.
//
// Django SPA counterpart to the static renderer's `assets/viewer.js`
// paint path. Groups claims by `anchor.page`, converts each
// PDF-space `bbox [x0, y0, x1, y1]` (origin bottom-left) to a CSS
// rect via `viewport.convertToViewportRectangle`, and paints one
// `<button class="lp-claim-anchor">` per anchored claim into the
// per-page `.lp-overlay` layer.
//
// Port binding (contract §4): figure claims carrying `figure_id` get
// `data-lp-port="figure"` + `data-lp-target=<figure_id>` so the
// `port-events.js` bus delegation picks up clicks and renders the
// evidence popup. Non-figure anchors dispatch `live-paper:claim`
// for the claims sidebar.
//
// Vanilla ES module — no build step.

import { claimText } from "./claim-order.js";
import { t } from "./i18n.js";

const STATUS_CLASS = {
  verified: "lp-status-verified",
  suspect: "lp-status-suspect",
  mismatch: "lp-status-mismatch",
  missing: "lp-status-missing",
  // claims.json 1.4 "unsourced" folds into the amber bucket (same as the
  // static renderer) — colour alias only, status word untouched.
  unsourced: "lp-status-suspect",
};

export function classFor(status) {
  return STATUS_CLASS[(status || "").toLowerCase()] || "";
}

export function groupClaimsByPage(claims, document = "manuscript") {
  const out = new Map();
  for (const c of claims || []) {
    const p = anchorIn(c, document)?.page;
    if (!Number.isInteger(p)) continue;
    if (!out.has(p)) out.set(p, []);
    out.get(p).push(c);
  }
  return out;
}

/**
 * Convert a PDF-space bbox `[x0, y0, x1, y1]` (origin bottom-left)
 * to a top-left CSS rect on the rendered canvas. Delegates to the
 * PDF.js viewport so the maths stays correct under any zoom.
 */
export function pdfBboxToCssRect(viewport, bbox) {
  const [vx0, vy0, vx1, vy1] = viewport.convertToViewportRectangle(bbox);
  const left = Math.min(vx0, vx1);
  const top = Math.min(vy0, vy1);
  const w = Math.abs(vx1 - vx0);
  const h = Math.abs(vy1 - vy0);
  return { left, top, w, h };
}

/**
 * Anchor resolution: the web API nests non-core claim fields under
 * ``extras`` (forward-compat passthrough — the loader never extends
 * the upstream claim shape), so the SPA reads ``claim.anchor`` with an
 * ``extras.anchor`` fallback. Same for ``figure_id`` below.
 */
export function pickAnchor(claim) {
  return claim?.anchor ?? claim?.extras?.anchor ?? null;
}

/** The bundle PDFs a claim can be printed in, in reading order. */
export const DOCUMENTS = ["manuscript", "supplementary"];

/**
 * A claim's place in *document*: the manuscript's is its `anchor`
 * (pickAnchor), the supplement's its `supplementary_anchor` (from the
 * supplement's anchors file; scitex_live_paper.bundle.SUPPLEMENTARY_ANCHOR).
 * A claim printed in both has a place in each.
 */
export function anchorIn(claim, document = "manuscript") {
  if (document === "supplementary") {
    return claim?.supplementary_anchor ?? claim?.extras?.supplementary_anchor ?? null;
  }
  return document === "manuscript" ? pickAnchor(claim) : null;
}

/** The documents *claim* is printed in, in reading order. */
export function claimDocuments(claim) {
  return DOCUMENTS.filter((document) => Number.isInteger(anchorIn(claim, document)?.page));
}

/** Where to show *claim*: *preferred* when it is printed there, else its first document. */
export function claimDocument(claim, preferred) {
  const documents = claimDocuments(claim);
  return documents.includes(preferred) ? preferred : documents[0] ?? null;
}

/** The pages of *document* the claim is printed on, in order, each once. */
export function claimPages(claim, document) {
  const anchor = anchorIn(claim, document);
  const places = [anchor, ...(Array.isArray(anchor?.occurrences) ? anchor.occurrences : [])];
  const pages = places.map((place) => place?.page).filter(Number.isInteger);
  return [...new Set(pages)].sort((a, b) => a - b);
}

/** "Main text, pages 3, 8", "Supplementary, page 2", both joined by "; ", or null. */
export function placementText(claim) {
  const names = { manuscript: "Main text", supplementary: "Supplementary" };
  const places = claimDocuments(claim).map((document) => {
    const pages = claimPages(claim, document);
    return t(pages.length > 1 ? "{document}, pages {n}" : "{document}, page {n}",
      { document: t(names[document]), n: pages.join(", ") });
  });
  return places.length ? places.join(t("; ")) : null;
}

export function paintClaimAnchor(overlayEl, viewport, claim) {
  const a = pickAnchor(claim);
  if (!a || !Array.isArray(a.bbox) || a.bbox.length !== 4) return null;
  const rect = pdfBboxToCssRect(viewport, a.bbox);

  const el = document.createElement("button");
  el.type = "button";
  el.className = `lp-claim-anchor ${classFor(claim.status)}`.trim();
  el.dataset.claimId = claim.claim_id;
  el.dataset.status = claim.status || "registered";
  el.style.left = `${rect.left}px`;
  el.style.top = `${rect.top}px`;
  el.style.width = `${rect.w}px`;
  el.style.height = `${rect.h}px`;
  el.title = claimText(claim) || claim.claim_id;
  el.setAttribute("aria-label", `Claim ${claim.claim_id}`);

  // Figure claims are port-backed evidence targets (contract §4).
  // The port-events bus listens for [data-lp-port] clicks at the
  // root and fetches api/port/figure/<id>. figure_id rides
  // claim.extras (loader passthrough), same as the anchor above.
  const figureId = claim.figure_id ?? claim?.extras?.figure_id ?? null;
  if (figureId) {
    el.setAttribute("data-lp-port", "figure");
    el.setAttribute("data-lp-target", figureId);
  }

  el.addEventListener("click", () => {
    overlayEl.dispatchEvent(
      new CustomEvent("live-paper:claim", {
        bubbles: true,
        detail: { id: claim.claim_id },
      })
    );
  });
  overlayEl.appendChild(el);
  return el;
}

/**
 * Create the per-page `.lp-overlay` layer inside *pageWrap* and
 * paint every anchored claim for that viewport. Returns the
 * overlay element (empty when *claimsForPage* is empty).
 */
export function paintPageOverlays(pageWrap, viewport, claimsForPage) {
  const overlay = document.createElement("div");
  overlay.className = "lp-overlay";
  pageWrap.appendChild(overlay);
  for (const claim of claimsForPage || []) {
    paintClaimAnchor(overlay, viewport, claim);
  }
  return overlay;
}
