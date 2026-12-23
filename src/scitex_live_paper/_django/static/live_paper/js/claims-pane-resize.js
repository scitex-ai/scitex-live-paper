// The claims pane's inner edge on a wide reader: drag it (or focus it and use
// the arrow keys) to make the pane wider or narrower, the paper taking the
// rest; its button folds the pane to the right edge. The width is remembered
// in this browser; a double click on the edge (or Home) returns to the
// default. The edge lives on the workspace, not in the pane, so it stays put
// while the pane's list scrolls. Folded, or on a narrow reader (the evidence
// drawer), there is no edge. Vanilla ES module.

import { isNarrowReader } from "./reader-layout.js";
import { t } from "./i18n.js";

const STORAGE_KEY = "livePaper.claimsWidth";
const MIN = 240;
/** The paper keeps at least this share of the workspace. */
const PAPER_SHARE = 0.4;
const STEP = 24;

/** Bind the edge; *fold* folds the pane (claims-pane.js). */
export function bindClaimsPaneResize(rootEl, fold) {
  const pane = rootEl.querySelector("#live-paper-claims");
  const workspace = rootEl.querySelector(".lp-reader-workspace");
  if (!pane || !workspace) return null;
  const edge = document.createElement("div");
  edge.className = "lp-claims-resize";
  edge.setAttribute("role", "separator");
  edge.setAttribute("aria-orientation", "vertical");
  edge.setAttribute("aria-controls", pane.id);
  edge.setAttribute("aria-label", t("Claims pane width"));
  edge.tabIndex = 0;
  edge.title = t("Drag to resize the claims pane (double-click: default width)");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lp-claims-edge-fold";
  button.setAttribute("aria-controls", pane.id);
  button.setAttribute("aria-label", t("Hide claims pane"));
  button.title = t("Hide claims pane") + " (C)";
  button.addEventListener("click", () => fold());
  edge.append(button);
  pane.after(edge);

  const place = () => {
    edge.style.insetInlineStart = pane.offsetLeft - 7 + "px";
    edge.style.insetBlockStart = pane.offsetTop + "px";
    edge.style.blockSize = pane.offsetHeight + "px";
  };
  const max = () => Math.max(MIN, workspace.clientWidth * (1 - PAPER_SHARE));
  function apply(width, remember) {
    if (width == null) {
      workspace.style.removeProperty("--lp-claims-width");
      pane.removeAttribute("data-width");
      edge.removeAttribute("aria-valuenow");
      if (remember) store(null);
      return;
    }
    const px = Math.round(Math.min(max(), Math.max(MIN, width)));
    workspace.style.setProperty("--lp-claims-width", px + "px");
    pane.setAttribute("data-width", String(px));
    edge.setAttribute("aria-valuenow", String(px));
    edge.setAttribute("aria-valuemin", String(MIN));
    edge.setAttribute("aria-valuemax", String(Math.round(max())));
    if (remember) store(px);
  }
  const saved = Number(read());
  if (saved > 0) apply(saved, false);

  const usable = () => !pane.hidden && !pane.hasAttribute("data-pane-folded") && !isNarrowReader(rootEl);
  let drag = null;
  edge.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || event.target.closest("button") || !usable()) return;
    event.preventDefault();
    drag = { id: event.pointerId, right: pane.getBoundingClientRect().right };
    edge.setPointerCapture(event.pointerId);
    rootEl.setAttribute("data-claims-resizing", "");
  });
  edge.addEventListener("pointermove", (event) => {
    if (drag?.id !== event.pointerId) return;
    apply(drag.right - event.clientX, false);
  });
  const end = () => {
    if (!drag) return;
    drag = null;
    rootEl.removeAttribute("data-claims-resizing");
    const width = Number(pane.getAttribute("data-width"));
    if (width > 0) store(width);
  };
  edge.addEventListener("lostpointercapture", end);
  edge.addEventListener("pointerup", end);
  edge.addEventListener("dblclick", (event) => {
    if (!event.target.closest("button")) apply(null, true);
  });
  edge.addEventListener("keydown", (event) => {
    if (event.target !== edge || !usable() || !["ArrowLeft", "ArrowRight", "Home"].includes(event.key)) return;
    event.preventDefault();
    if (event.key === "Home") return apply(null, true);
    const now = pane.getBoundingClientRect().width;
    apply(now + (event.key === "ArrowLeft" ? STEP : -STEP), true);
  });
  // A smaller window keeps the paper its share; the edge follows the pane.
  const observer = new ResizeObserver(() => {
    const width = Number(pane.getAttribute("data-width"));
    if (width > 0 && width > max()) apply(width, false);
    place();
  });
  observer.observe(workspace);
  observer.observe(pane);
  new MutationObserver(() => requestAnimationFrame(place))
    .observe(pane, { attributes: true, attributeFilter: ["data-pane-folded", "hidden"] });
  place();
  return { apply, place };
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
    if (value == null) localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, String(value));
  } catch {
    // Private mode or blocked storage: the width still applies for this visit.
  }
}
