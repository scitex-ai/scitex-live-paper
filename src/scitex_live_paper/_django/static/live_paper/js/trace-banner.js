import { fetchOrNull, withBundleContext } from "./_utils.js";

// The evidence banner above the reader: the provider's trace summary, one
// counter chip per evidence state, and the bundle's optional reproduction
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

/** One chip per evidence state: "✗ Not supported: 0", needing inspection first. */
export function stateChips(packet) {
  const chips = document.createElement("span");
  chips.className = "lp-trace-states";
  chips.setAttribute("aria-label", "Claims by evidence state");
  for (const [state, label] of Object.entries(packet.states || {})) {
    const chip = document.createElement("span");
    chip.className = "lp-support-badge lp-trace-state";
    chip.dataset.support = state;
    chip.dataset.count = String(packet.counts?.[state] ?? 0);
    chip.textContent = `${packet.symbols?.[state] ?? ""} ${label}: ${packet.counts?.[state] ?? 0}`.trim();
    chips.append(chip);
  }
  return chips;
}

export function renderTraceSummary(rootEl, apiBase, packet) {
  if (!packet?.counts) return;
  const banner = rootEl.querySelector("#live-paper-trace-status");
  if (!banner) return;
  const summary = document.createElement("a");
  summary.className = "lp-trace-summary";
  summary.href = withBundleContext(reviewPacketUrl(apiBase));
  const total = packet.supported.length + packet.needs_inspection.length;
  if (total === 0) return;
  const provider = packet.provider?.name;
  const label = typeof provider === "string" && provider
    ? `${provider[0].toUpperCase()}${provider.slice(1)} calculation traces`
    : "Calculation traces";
  const verified = document.createElement("strong");
  verified.className = "lp-trace-verified";
  verified.textContent = packet.counts.supported + " verified";
  const inspect = document.createElement("strong");
  inspect.className = "lp-trace-inspect";
  inspect.textContent = packet.needs_inspection.length + " to inspect";
  summary.dataset.needsInspection = String(packet.needs_inspection.length > 0);
  summary.append(label, " · ", verified, " · ", inspect);
  const receipt = selfProofElement(packet.self_proof);
  banner.replaceChildren(summary, stateChips(packet), ...(receipt ? [receipt] : []));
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
