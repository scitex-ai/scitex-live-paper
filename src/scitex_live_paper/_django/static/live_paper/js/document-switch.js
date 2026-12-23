// The Main / Supplementary switch: in the toolbar's row, or over the paper.
//
// Shown only when the bundle carries more than one PDF (bundle-info
// `documents`: the manuscript and its supplement). A button shows its
// document (PDFViewer.showDocument); the pressed button follows every switch,
// including one a claim, a coverage finding or a link makes
// (`live-paper:document` on the reader).

import { isNarrowReader } from "./reader-layout.js";
import { t } from "./i18n.js";

const LABELS ={ manuscript: "Main", supplementary: "Supplementary" };

/** Mount the switch (toolbar row, or over the paper when narrow); null for a one-PDF bundle. */
export function bindDocumentSwitch(rootEl, pdfContainer, viewer, documents) {
  const types = (documents || []).map((doc) => doc?.doc_type ?? doc).filter((type) => LABELS[type]);
  if (types.length < 2) return null;
  const bar = document.createElement("div");
  bar.className = "lp-document-switch";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", t("Document"));
  const buttons = new Map();
  for (const type of types) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.document = type;
    button.textContent = t(LABELS[type]);
    button.setAttribute("aria-pressed", String(type === (viewer.docType ?? "manuscript")));
    button.addEventListener("click", () => void viewer.showDocument(type));
    buttons.set(type, button);
    bar.append(button);
  }
  // It takes no height from the paper. On a wide reader it sits in the
  // toolbar's row, after the PDF / HTML tabs; on a narrow one it floats over
  // the paper's top-left corner (as the full-screen button floats over the
  // top-right), outside the paper's scroll box, so it stays in view however
  // far the paper scrolls (the toolbar hides while a phone scrolls) and a
  // drag on the paper never takes its clicks.
  const status = rootEl.querySelector(".live-paper-status");
  const scroller = pdfContainer.closest(".lp-reader-document") ?? pdfContainer;
  const place = () => {
    const inToolbar = Boolean(status) && !isNarrowReader(rootEl);
    bar.dataset.place = inToolbar ? "toolbar" : "paper";
    if (!inToolbar) {
      if (bar.nextElementSibling !== scroller) scroller.before(bar);
      return;
    }
    const tabs = status.querySelector(".lp-format-tabs");
    if (tabs && bar.previousElementSibling !== tabs) tabs.after(bar);
    else if (!tabs && bar.parentElement !== status) status.prepend(bar);
  };
  place();
  new ResizeObserver(place).observe(rootEl);
  function select(type) {
    for (const [key, button] of buttons) button.setAttribute("aria-pressed", String(key === type));
    rootEl.dataset.document = type;
  }
  rootEl.addEventListener("live-paper:document", (event) => select(event.detail?.document));
  select(viewer.docType ?? "manuscript");
  return { element: bar, select };
}
