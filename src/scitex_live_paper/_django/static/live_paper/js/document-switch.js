// The Main / Supplementary switch above the paper.
//
// Shown only when the bundle carries more than one PDF (bundle-info
// `documents`: the manuscript and its supplement). A button shows its
// document (PDFViewer.showDocument); the pressed button follows every switch,
// including one a claim, a coverage finding or a link makes
// (`live-paper:document` on the reader).

const LABELS = { manuscript: "Main", supplementary: "Supplementary" };

/** Mount the switch before *pdfContainer*; returns null for a one-PDF bundle. */
export function bindDocumentSwitch(rootEl, pdfContainer, viewer, documents) {
  const types = (documents || []).map((doc) => doc?.doc_type ?? doc).filter((type) => LABELS[type]);
  if (types.length < 2) return null;
  const bar = document.createElement("div");
  bar.className = "lp-document-switch";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Document");
  const buttons = new Map();
  for (const type of types) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.document = type;
    button.textContent = LABELS[type];
    button.setAttribute("aria-pressed", String(type === (viewer.docType ?? "manuscript")));
    button.addEventListener("click", () => void viewer.showDocument(type));
    buttons.set(type, button);
    bar.append(button);
  }
  pdfContainer.before(bar);
  function select(type) {
    for (const [key, button] of buttons) button.setAttribute("aria-pressed", String(key === type));
    rootEl.dataset.document = type;
  }
  rootEl.addEventListener("live-paper:document", (event) => select(event.detail?.document));
  select(viewer.docType ?? "manuscript");
  return { element: bar, select };
}
