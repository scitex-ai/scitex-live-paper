import { withBundleContext } from "./_utils.js";

export async function showClaimCoverage(apiBase, viewer, status) {
  if (!status) return;
  status.hidden = false;
  status.textContent = "Checking for unregistered claims…";
  try {
    const response = await fetch(withBundleContext(apiBase + "claim-coverage"), {
      credentials: "same-origin",
    });
    if (!response.ok) throw new Error("Coverage request failed");
    const { findings, state } = await response.json();
    if (!Array.isArray(findings) || !["complete", "partial"].includes(state)) {
      throw new Error("Coverage scan unavailable");
    }
    viewer.setCoverage(findings);
    const scope = state === "partial" ? "Partial coverage check" : "Coverage check";
    status.textContent = findings.length
      ? `${scope} · ${findings.length} unregistered ${findings.length === 1 ? "item" : "items"} to review (dashed amber marks)`
      : `${scope} · No unregistered items detected`;
  } catch {
    status.textContent = "Coverage check unavailable";
  }
}
