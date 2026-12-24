import { markMeaning, toOverlays } from "./pdf-viewer.js";
import { t } from "./i18n.js";

export function bindPdfDownloads(root, claims, original) {
  const options = root.querySelector(".lp-pdf-download");
  if (!options) return;
  const status = options.querySelector("[role='status']");
  const menu = options.querySelector("details");
  const buttons = [...options.querySelectorAll("button")];
  function graphSelection() {
    const detail = root.querySelector(".lp-claim-detail");
    // A provider drawing (<img>, contract 1.4.0; kept unshown beside the
    // pane's chain) or the bundle graph (<svg>).
    const svg = detail?.querySelector(
      ".lp-claim-chain > img.lp-graph-image, .lp-claim-dag-svg :is(img.lp-graph-image, svg)");
    return svg ? { svg, claim: detail.dataset.claimId } : null;
  }

  const withGraph = options.querySelector('[data-pdf-export="graph"]');
  let busy = false;
  function update() { withGraph.disabled = busy || !graphSelection(); }
  const sidebar = root.querySelector(".live-paper-claims");
  if (sidebar) new MutationObserver(update).observe(sidebar, { childList: true, subtree: true });

  for (const button of buttons) {
    button.addEventListener("click", async () => {
      if (busy) return;
      const graph = button === withGraph ? graphSelection() : null;
      if (button === withGraph && !graph) return;
      const style = getComputedStyle(root);
      const marks = claims.flatMap((claim) => toOverlays(claim)).map(mark => ({
        ...mark,
        color: pdfColor(style, mark.status),
      }));
      const graphCopy = graph && { ...graph, svg: graph.svg.cloneNode(true) };
      busy = true;
      buttons.forEach(control => { control.disabled = true; });
      status.textContent = t("Preparing PDF…");
      try {
        const module = await import(options.dataset.exportSrc || new URL("./pdf-export-entry.js", import.meta.url).href);
        const response = await fetch(original);
        if (!response.ok) throw new Error(t("Original PDF could not be downloaded."));
        const bytes = await module.exportReaderPdf(await response.arrayBuffer(), marks, graphCopy);
        const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
        const link = document.createElement("a");
        link.href = url;
        link.download = graph ? "manuscript-with-evidence-graph.pdf" : "manuscript-highlighted.pdf";
        link.click();
        menu.open = false;
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        status.textContent = "";
      } catch (error) {
        status.textContent = error.message || t("PDF export failed.");
      } finally {
        busy = false;
        buttons.forEach(control => { control.disabled = false; });
        update();
      }
    });
  }
  update();
  options.hidden = false;
}

/** The mark's colour in the reader (claim-marks.css), as 0-1 red, green, blue. */
function pdfColor(style, status) {
  const group = ["sentence", "neutral"].includes(status) ? "sentence" : status === "changed" ? "failed" : markMeaning(status);
  const hex = style.getPropertyValue("--lp-group-" + group).trim();
  const digits = /^#[\da-f]{6}$/i.test(hex) ? hex.slice(1) : "6e7681";
  return digits.match(/../g).map(value => parseInt(value, 16) / 255);
}
