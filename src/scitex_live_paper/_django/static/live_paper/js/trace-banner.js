import { claimsInText } from "./claims-in-text.js";
import { withBundleContext } from "./_utils.js";
import { claimSummaryElement } from "./claim-summary.js";
import { requestError, showRequestError } from "./request-errors.js";
import { t } from "./i18n.js";

// The summary in All claims: the counts per Key state and per
// kind, the provider's review packet, and the bundle's optional reproduction
// receipt. Vanilla ES module.

/** The URL of the review packet beside `apiBase` (`…/review.json`). */
export function reviewPacketUrl(apiBase) {
  return new URL("../review.json", new URL(apiBase, location.href)).href;
}

/**
 * The provider's review packet (null when the bundle has none) and, when it
 * could not be read because it is over its size limit or the server is busy,
 * the worded failure to show the reader (request-errors.js).
 */
export async function loadReviewPacket(apiBase) {
  try {
    const response = await fetch(withBundleContext(reviewPacketUrl(apiBase)),
      { headers: { Accept: "application/json" } });
    if (response.ok) {
      const packet = await response.json();
      return { packet: packet?.counts ? packet : null, failure: null };
    }
    const failure = await requestError(response);
    return { packet: null, failure: response.status === 413 || failure.retry ? failure : null };
  } catch {
    return { packet: null, failure: null };
  }
}

/** The provider's review packet, or null when the bundle has none. */
export async function fetchReviewPacket(apiBase) {
  return (await loadReviewPacket(apiBase)).packet;
}

/**
 * The provider's name as a link to its records as text (`review.txt`: the
 * packet's content for people to read), or null without a packet.
 */
function providerLink(apiBase, packet) {
  if (!packet?.counts) return null;
  const link = document.createElement("a");
  link.className = "lp-trace-summary";
  link.href = withBundleContext(reviewPacketUrl(apiBase).replace(/review\.json$/, "review.txt"));
  const provider = packet.provider?.name;
  link.textContent = typeof provider === "string" && provider
    ? t("{provider} calculation traces", { provider: `${provider[0].toUpperCase()}${provider.slice(1)}` })
    : t("Calculation traces");
  return link;
}

/**
 * The banner: the claims counted per Key state and per kind (claim-summary.js),
 * then the provider's review packet link and the bundle's reproduction receipt.
 * `claimsPayload` is the claims API response (claims + legend); `packet` the
 * provider's review packet, or null; `failure` why it could not be read, which
 * the banner says in plain words (with "Try again" when that may help).
 */
export function renderTraceSummary(rootEl, apiBase, packet, claimsPayload, failure = null) {
  const banner = rootEl.querySelector("#live-paper-trace-status");
  if (!banner) return;
  const summary = claimSummaryElement(
    claimsPayload && claimsInText(claimsPayload.claims), claimsPayload?.legend, claimsPayload?.citations);
  if (!summary) return;
  const extras = [providerLink(apiBase, packet), selfProofElement(packet?.self_proof)];
  if (failure) {
    const note = document.createElement("div");
    // Retrying reloads the packet the way a re-verification does (viewer.js).
    showRequestError(note, failure, () => rootEl.dispatchEvent(
      new CustomEvent("live-paper:evidence-updated")));
    extras.push(note.firstElementChild);
  }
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
    line.textContent = t("self-proof FAILED on {date}: {first}", { date: receipt.date, first });
  } else {
    const { ok, committed } = receipt.claims;
    line.textContent =
      t("self-proof: {ok}/{committed} claims re-derived from a fresh checkout on {date}", { ok, committed, date: receipt.date });
  }
  const commit = receipt.source?.commit;
  if (commit) {
    const ref = receipt.source.ref ? ` (${receipt.source.ref})` : "";
    line.title = `commit ${commit.slice(0, 7)}${ref}`;
  }
  return line;
}
