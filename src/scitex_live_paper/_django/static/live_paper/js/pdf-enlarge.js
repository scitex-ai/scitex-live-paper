// The full-screen PDF view: the reader fills the viewport (pdf-enlarge.css),
// so the paper, its claim marks and the evidence pane stay the very same
// elements -- the marks stay clickable and the page in view stays in view.
// No buttons: F or the PDF's right-click / long-press menu opens it; F, Esc,
// that menu or the browser's Back button leave it. Zoom is Ctrl/Cmd + + / - /
// 0, Ctrl + wheel or a pinch. Vanilla ES module.

import { closeClaimDetail } from "./claim-details.js";
import { setImmersive } from "./immersive.js";

const ENLARGED = "data-pdf-enlarged";
/** The history entry the enlarged view adds, so Back on a phone leaves it. */
const HISTORY_KEY = "livePaperPdfEnlarged";
/** Ctrl/Cmd + key -> zoom action (as graph-controls.js's scoped zoom). */
const ZOOM_KEYS = { __proto__: null, "+": "in", "=": "in", "-": "out", "0": "reset" };
/** Wheel delta (px) per zoom step, and the pinch ratio per step. */
const WHEEL_STEP = 40;
const PINCH_STEP = 1.2;

/**
 * Bind the full-screen view and the reader's zoom keys to `viewer` (a
 * PDFViewer). Returns `{ isOpen, toggle, destroy }`; the PDF context menu
 * (pdf-context-menu.js) offers `toggle` as "Full screen".
 */
export function bindPdfEnlarge(rootEl, viewer) {
  const paper = rootEl.querySelector(".lp-reader-document");
  if (!paper) return { isOpen: () => false, toggle() {}, destroy() {} };
  const sidebar = rootEl.querySelector("#live-paper-claims");
  const listeners = new AbortController();
  const { signal } = listeners;
  const isOpen = () => rootEl.hasAttribute(ENLARGED);
  let sidebarWasFocused = false;

  function show(open) {
    if (open === isOpen()) return;
    rootEl.toggleAttribute(ENLARGED, open);
    // Ask the host to hide its own chrome (header, dock) while it is open.
    setImmersive("full", open);
    if (sidebar) {
      // The enlarged view opens on the paper alone; a claim selected in it
      // brings its evidence back (viewer.js clears data-document-focused).
      if (open) {
        sidebarWasFocused = sidebar.hasAttribute("data-document-focused");
        sidebar.setAttribute("data-document-focused", "");
      } else {
        sidebar.toggleAttribute("data-document-focused", sidebarWasFocused);
      }
    }
    // Back to a whole page on leaving: a zoom chosen for the full screen is too
    // large for the pane. The refit keeps the page in view (PDFViewer.keepPosition).
    if (!open && viewer.manualZoom !== undefined) viewer.zoomAt("reset");
    paper.focus({ preventScroll: true });
  }

  function open() {
    if (isOpen()) return;
    if (!history.state?.[HISTORY_KEY]) {
      history.pushState({ ...(history.state ?? {}), [HISTORY_KEY]: true }, "");
    }
    show(true);
  }

  function close() {
    if (!isOpen()) return;
    // Leave through the history entry open() added; popstate then closes.
    if (history.state?.[HISTORY_KEY]) history.back();
    else show(false);
  }

  const toggle = () => (isOpen() ? close() : open());
  window.addEventListener("popstate", () => {
    if (isOpen() && !history.state?.[HISTORY_KEY]) show(false);
  }, { signal });

  // Esc leaves the enlarged view, after the layers above it: an evidence popup
  // takes Esc first (it prevents the default), and so does a claim shown in
  // the evidence pane (this Esc closes it; the next Esc leaves the view).
  let claimShown = false;
  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape") claimShown = isOpen() && claimPaneShown(sidebar);
  }, { capture: true, signal });
  window.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !isOpen() || event.defaultPrevented || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea")) return;
    event.preventDefault();
    if (!claimShown) close();
    else if (claimPaneShown(sidebar)) closeClaimDetail(sidebar);
  }, { signal });

  // Ctrl/Cmd + + / - / 0 zoom the paper, not the browser page: the scoped zoom
  // (pdf-viewer.js) takes the key when the pointer is over the paper; this
  // takes it otherwise, unless another control (the claims pane, a menu) has
  // focus: the paper is what the reader page is for.
  const pane = paper.closest(".lp-manuscript-pane") ?? paper;
  window.addEventListener("keydown", (event) => {
    const action = ZOOM_KEYS[event.key];
    if (!action || event.defaultPrevented || !(event.ctrlKey || event.metaKey) ||
        event.altKey || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
    const focus = document.activeElement;
    const elsewhere = focus && focus !== document.body && !pane.contains(focus);
    if (!isOpen() && elsewhere) return;
    event.preventDefault();
    viewer.zoomAt(action);
  }, { signal });

  // F opens or leaves the full-screen view, Shift + F opens the reader in a
  // new window (full screen), W fits the page width (not while typing, and
  // not with Ctrl / Cmd / Alt: Ctrl + F still finds text).
  window.addEventListener("keydown", (event) => {
    const key = event.key?.toLowerCase();
    if ((key !== "f" && key !== "w") || event.defaultPrevented || event.repeat ||
        event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
    const active = document.activeElement;
    if (!isOpen() && active && active !== document.body && !pane.contains(active)) return;
    event.preventDefault();
    if (key === "w") viewer.zoomAt("fit-width");
    else if (event.shiftKey) window.open(fullWindowUrl(), "_blank", "noopener");
    else toggle();
  }, { signal });

  // Ctrl + wheel (a trackpad pinch arrives as one) and a two-finger pinch zoom
  // the paper around the pointer, in both views.
  let wheel = 0;
  paper.addEventListener("wheel", (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    wheel += event.deltaY;
    if (Math.abs(wheel) < WHEEL_STEP) return;
    viewer.zoomAt(wheel < 0 ? "in" : "out", { x: event.clientX, y: event.clientY });
    wheel = 0;
  }, { passive: false, signal });
  let pinch = null;
  paper.addEventListener("touchstart", (event) => {
    pinch = event.touches.length === 2 ? spread(event.touches) : null;
  }, { passive: true, signal });
  paper.addEventListener("touchmove", (event) => {
    if (!pinch || event.touches.length !== 2) return;
    event.preventDefault();
    const now = spread(event.touches);
    const ratio = now.distance / pinch.distance;
    if (ratio < PINCH_STEP && ratio > 1 / PINCH_STEP) return;
    viewer.zoomAt(ratio > 1 ? "in" : "out", now.center);
    pinch = now;
  }, { passive: false, signal });
  paper.addEventListener("touchend", () => { pinch = null; }, { signal });

  return {
    isOpen,
    toggle,
    destroy() {
      if (isOpen()) show(false);
      listeners.abort();
    },
  };
}

/** A claim's evidence is open in the pane (claim-details.js closes it on Esc). */
function claimPaneShown(sidebar) {
  const selection = sidebar?.querySelector("#lp-selection-panel");
  return Boolean(selection && !sidebar.hidden && !sidebar.hasAttribute("data-document-focused") &&
    !selection.hidden && selection.querySelector(".lp-claim-detail"));
}

function spread(touches) {
  const [a, b] = [touches[0], touches[1]];
  return {
    distance: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1,
    center: { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 },
  };
}

/** The query parameter that opens the reader straight in its full-screen view. */
export const FULL_WINDOW_PARAM = "lp_view";

/** This reader's address, opening in its full-screen view (claim marks and all). */
export function fullWindowUrl(href = location.href) {
  const url = new URL(href);
  url.searchParams.set(FULL_WINDOW_PARAM, "full");
  return url.href;
}

/**
 * In a window opened by "Open in new window" (the right-click menu, or
 * Shift + F), the full-screen view from the start; Esc, F or Back leave it.
 */
export function bindOpenInNewWindow(rootEl, viewer) {
  const opened = new URL(location.href).searchParams.get(FULL_WINDOW_PARAM) === "full";
  if (opened && viewer.fullScreen && !viewer.fullScreen.isOpen()) viewer.fullScreen.toggle();
}
