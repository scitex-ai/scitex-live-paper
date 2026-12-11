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

export function paintClaimCoverage(surface, findings = []) {
  surface.element.querySelector(":scope > .lp-coverage-layer")?.remove();
  if (!findings.length) return;
  const layer = document.createElement("div");
  layer.className = "lp-coverage-layer";
  layer.setAttribute("aria-hidden", "true");
  for (const { bbox, kind } of findings) {
    const [x0, y0, x1, y1] = surface.pdfToViewportRect(bbox);
    const marker = document.createElement("span");
    marker.className = "lp-coverage-mark";
    marker.dataset.kind = kind;
    Object.assign(marker.style, {
      left: `${Math.min(x0, x1)}px`,
      top: `${Math.min(y0, y1)}px`,
      width: `${Math.abs(x1 - x0)}px`,
      height: `${Math.abs(y1 - y0)}px`,
    });
    layer.append(marker);
  }
  surface.element.append(layer);
}
