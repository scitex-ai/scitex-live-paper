import { withBundleContext } from "./_utils.js";

const KIND = { number: "Number", figure: "Figure", table: "Table", reference: "Citation" };
const DOCUMENT = { manuscript: "Main", supplementary: "Supplementary" };

/**
 * The coverage check, shown in the claims pane (not above the paper): one
 * line, and with findings a collapsed list of them; each finding, chosen,
 * brings its dashed amber mark into view (*locate*({page, bbox})).
 */
export async function showClaimCoverage(apiBase, viewer, status, { locate } = {}) {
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
    if (!findings.length) {
      status.textContent = `${scope} · No unregistered items detected`;
      return;
    }
    const details = document.createElement("details");
    details.className = "lp-coverage-findings";
    const summary = document.createElement("summary");
    summary.textContent = `${scope} · ${findings.length} unregistered ` +
      `${findings.length === 1 ? "item" : "items"} to review (dashed amber marks)`;
    const list = document.createElement("ol");
    for (const finding of findings) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      // With a supplement each finding names its document ("Supplementary p. 3").
      const where = DOCUMENT[finding.document] ? `${DOCUMENT[finding.document]} p. ` : "p. ";
      button.textContent = `${where}${finding.page} · ${KIND[finding.kind] ?? "Item"} ${finding.label ?? ""}`.trim();
      if (finding.document) button.dataset.document = finding.document;
      const target = { page: finding.page, bbox: finding.bbox,
        ...(finding.document ? { document: finding.document } : {}) };
      button.addEventListener("click", () => (locate ?? ((f) => viewer.goTo?.(f) ?? viewer.navigation?.goTo(f)))(target));
      item.append(button);
      list.append(item);
    }
    details.append(summary, list);
    status.replaceChildren(details);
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
