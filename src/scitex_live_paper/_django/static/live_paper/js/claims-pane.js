// The claims pane folds to the right edge on a wide reader: a slim tab stays
// there to bring it back, and the paper takes the width it frees. C, the tab,
// or the PDF's right-click menu fold and unfold it; the choice is remembered
// in this browser. A claim chosen on the paper unfolds it for that claim
// (without changing the remembered choice). On a narrow reader the pane is the
// evidence drawer and this does nothing. Vanilla ES module.

import { isNarrowReader } from "./reader-layout.js";
import { bindClaimsPaneResize } from "./claims-pane-resize.js";
import { t } from "./i18n.js";

const FOLDED = "data-pane-folded";
const STORAGE_KEY = "livePaper.claimsPane";

/**
 * Bind the fold to `rootEl`'s claims pane. Returns `{ isFolded, toggle }`
 * (also kept on `rootEl._lpClaimsPane` for the PDF's context menu).
 */
export function bindClaimsPane(rootEl) {
  const pane = rootEl.querySelector("#live-paper-claims");
  if (!pane) return null;
  const tab = document.createElement("button");
  tab.type = "button";
  tab.className = "lp-claims-fold";
  tab.setAttribute("aria-controls", pane.id);
  tab.title = t("Claims pane") + " (C)";
  pane.prepend(tab);

  const isFolded = () => pane.hasAttribute(FOLDED);
  function show(folded, remember) {
    pane.toggleAttribute(FOLDED, folded);
    tab.setAttribute("aria-expanded", String(!folded));
    tab.setAttribute("aria-label", t(folded ? "Show claims pane" : "Hide claims pane"));
    const label = document.createElement("span");
    label.textContent = t("Claims");
    tab.replaceChildren(...(folded ? [label] : []));
    if (remember) store(folded ? "folded" : "open");
  }
  const toggle = () => show(!isFolded(), true);
  show(read() === "folded", false);

  tab.addEventListener("click", toggle);
  // A claim chosen on the paper shows its evidence: unfold for it.
  rootEl.addEventListener("live-paper:claim", (event) => {
    if (!event.detail?.preview && isFolded()) show(false, false);
  });
  window.addEventListener("keydown", (event) => {
    if (event.key?.toLowerCase() !== "c" || event.defaultPrevented || event.repeat ||
        event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
    if (pane.hidden || isNarrowReader(rootEl)) return;
    event.preventDefault();
    toggle();
  });

  // Its width: drag the inner edge; remembered (claims-pane-resize.js).
  bindClaimsPaneResize(rootEl, () => show(true, true));

  const api = { isFolded, toggle, available: () => !pane.hidden && !isNarrowReader(rootEl) };
  rootEl._lpClaimsPane = api;
  return api;
}

function read() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function store(value) {
  try {
    localStorage.setItem(STORAGE_KEY, value);
  } catch {
    // Private mode or blocked storage: the fold still works for this visit.
  }
}
