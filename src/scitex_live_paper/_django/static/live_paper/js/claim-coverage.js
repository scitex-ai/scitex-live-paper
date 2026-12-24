import { withBundleContext } from "./_utils.js";
import { t } from "./i18n.js";
import { requestError, showRequestError } from "./request-errors.js";

const KIND = { number: "Number", figure: "Figure", table: "Table", reference: "Citation" };
const DOCUMENT = { manuscript: "Main", supplementary: "Supplementary" };

/**
 * The coverage check, shown in the claims pane (not above the paper): one
 * line, and with findings a collapsed list of them; each finding, chosen,
 * brings its dashed amber mark into view (*locate*({page, bbox})).
 *
 * The dashed marks are drawn only while the list is open (or once a finding
 * was chosen): a paper whose every number is a claim still has table chrome
 * (headers, units, dates) the scan lists, and boxing it all at first sight
 * reads as an error. `data-coverage-shown` on the reader root gates them
 * (css/claim-marks.css).
 */
export async function showClaimCoverage(apiBase, viewer, status, { locate } = {}) {
  if (!status) return;
  status.hidden = false;
  status.textContent = t("Checking for unregistered claims…");
  const root = status.closest("#live-paper-root");
  const showMarks = (shown) => {
    if (root) root.toggleAttribute("data-coverage-shown", shown);
  };
  try {
    const response = await fetch(withBundleContext(apiBase + "claim-coverage"), {
      credentials: "same-origin",
    });
    if (response.status === 503) {
      // Others are reading PDFs: say so, and let the reader ask again.
      showRequestError(status, await requestError(response, status),
        () => showClaimCoverage(apiBase, viewer, status, { locate }));
      return;
    }
    if (!response.ok) throw new Error("Coverage request failed");
    const { findings, state } = await response.json();
    if (!Array.isArray(findings) || !["complete", "partial"].includes(state)) {
      throw new Error("Coverage scan unavailable");
    }
    viewer.setCoverage(findings);
    const scope = t(state === "partial" ? "Partial coverage check" : "Coverage check");
    if (!findings.length) {
      status.textContent = t("{scope} · No unregistered items found (numbers written as words are not checked)", { scope });
      return;
    }
    const details = document.createElement("details");
    details.className = "lp-coverage-findings";
    details.addEventListener("toggle", () => showMarks(details.open));
    const summary = document.createElement("summary");
    summary.textContent = t(
      findings.length === 1
        ? "{scope} · {n} unregistered item to review (dashed amber marks)"
        : "{scope} · {n} unregistered items to review (dashed amber marks)",
      { scope, n: findings.length },
    );
    const list = document.createElement("ol");
    for (const finding of findings) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      // With a supplement each finding names its document ("Supplementary p. 3").
      const where = DOCUMENT[finding.document] ? `${t(DOCUMENT[finding.document])} p. ` : "p. ";
      const kind = t(KIND[finding.kind] ?? "Item");
      button.textContent = `${where}${finding.page} · ${kind} ${finding.label ?? ""}`.trim();
      if (finding.document) button.dataset.document = finding.document;
      const target = { page: finding.page, bbox: finding.bbox,
        ...(finding.document ? { document: finding.document } : {}) };
      button.addEventListener("click", () => {
        showMarks(true);
        (locate ?? ((f) => viewer.goTo?.(f) ?? viewer.navigation?.goTo(f)))(target);
      });
      item.append(button);
      list.append(item);
    }
    details.append(summary, list);
    status.replaceChildren(details);
  } catch {
    status.textContent = t("Coverage check unavailable");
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
