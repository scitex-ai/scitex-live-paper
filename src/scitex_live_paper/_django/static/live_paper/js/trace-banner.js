import { fetchOrNull, withBundleContext } from "./_utils.js";
import { claimSummaryElement } from "./claim-summary.js";

// The evidence banner above the reader: the claims per Key state and per
// kind, the provider's review packet, and the bundle's optional reproduction
// receipt. Vanilla ES module.

/** The URL of the review packet beside `apiBase` (`…/review.json`). */
export function reviewPacketUrl(apiBase) {
  return new URL("../review.json", new URL(apiBase, location.href)).href;
}

/** The provider's review packet, or null when the bundle has none. */
export async function fetchReviewPacket(apiBase) {
  const packet = await fetchOrNull(reviewPacketUrl(apiBase));
  return packet?.counts ? packet : null;
}

/** The provider's name as a link to its review packet, or null without a packet. */
function providerLink(apiBase, packet) {
  if (!packet?.counts) return null;
  const link = document.createElement("a");
  link.className = "lp-trace-summary";
  link.href = withBundleContext(reviewPacketUrl(apiBase));
  const provider = packet.provider?.name;
  link.textContent = typeof provider === "string" && provider
    ? `${provider[0].toUpperCase()}${provider.slice(1)} calculation traces`
    : "Calculation traces";
  return link;
}

/**
 * The banner: the claims counted per Key state and per kind (claim-summary.js),
 * then the provider's review packet link and the bundle's reproduction receipt.
 * `claimsPayload` is the claims API response (claims + legend); `packet` the
 * provider's review packet, or null.
 */
export function renderTraceSummary(rootEl, apiBase, packet, claimsPayload) {
  const banner = rootEl.querySelector("#live-paper-trace-status");
  if (!banner) return;
  const summary = claimSummaryElement(
    claimsPayload?.claims, claimsPayload?.legend, claimsPayload?.citations);
  if (!summary) return;
  const extras = [providerLink(apiBase, packet), selfProofElement(packet?.self_proof)];
  banner.replaceChildren(summary, ...extras.filter(Boolean));
  banner.hidden = false;
}

/**
 * The bundle's optional reproduction receipt (`self-proof.json`, packet
 * `self_proof`) as one line, or null when the bundle has none. Worded like
 * `self_proof_line` in evidence/_packet.py, which the evidence view uses.
 */
export function selfProofElement(receipt) {
  if (!receipt?.claims || !receipt.date) return null;
  const line = document.createElement("span");
  line.className = "lp-trace-self-proof";
  line.dataset.verdict = receipt.verdict;
  if (receipt.verdict === "FAIL") {
    const first = receipt.failures?.[0] ?? "no failure detail recorded";
    line.textContent = `self-proof FAILED on ${receipt.date}: ${first}`;
  } else {
    const { ok, committed } = receipt.claims;
    line.textContent =
      `self-proof: ${ok}/${committed} claims re-derived from a fresh checkout on ${receipt.date}`;
  }
  const commit = receipt.source?.commit;
  if (commit) {
    const ref = receipt.source.ref ? ` (${receipt.source.ref})` : "";
    line.title = `commit ${commit.slice(0, 7)}${ref}`;
  }
  return line;
}
