// The enlarged PDF view: the reader fills the viewport (pdf-enlarge.css), so
// the paper, its claim marks and the evidence pane stay the very same
// elements -- the marks stay clickable and the page in view stays in view.
// Esc, the toolbar's close button or the browser's Back button leave it.
// Vanilla ES module.

const ENLARGED = "data-pdf-enlarged";
/** The history entry the enlarged view adds, so Back on a phone leaves it. */
const HISTORY_KEY = "livePaperPdfEnlarged";
/** Wheel delta (px) per zoom step, and the pinch ratio per step. */
const WHEEL_STEP = 40;
const PINCH_STEP = 1.2;

/**
 * Bind the toolbar's enlarge button and zoom controls to `viewer` (a
 * PDFViewer). Returns a function that unbinds everything.
 */
export function bindPdfEnlarge(rootEl, viewer) {
  const button = rootEl.querySelector(".lp-pdf-enlarge");
  const controls = rootEl.querySelector(".lp-pdf-zoom");
  const paper = rootEl.querySelector(".lp-reader-document");
  if (!button || !controls || !paper) return () => {};
  const sidebar = rootEl.querySelector("#live-paper-claims");
  const listeners = new AbortController();
  const { signal } = listeners;
  const isOpen = () => rootEl.hasAttribute(ENLARGED);
  let sidebarWasFocused = false;

  function show(open) {
    if (open === isOpen()) return;
    rootEl.toggleAttribute(ENLARGED, open);
    controls.hidden = !open;
    button.title = open ? "Close enlarged view" : "Enlarge PDF";
    button.setAttribute("aria-label", button.title);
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
    // Back to fit width on leaving: a zoom chosen for the full screen is too
    // large for the pane. The refit keeps the page in view (PDFViewer.keepPosition).
    if (!open && viewer.manualZoom !== undefined) viewer.zoomAt("reset");
    (open ? paper : button).focus({ preventScroll: true });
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

  button.hidden = false;
  button.addEventListener("click", () => (isOpen() ? close() : open()), { signal });
  controls.addEventListener("click", (event) => {
    const action = event.target.closest?.("[data-pdf-zoom]")?.dataset.pdfZoom;
    if (action) viewer.zoomAt(action);
  }, { signal });
  window.addEventListener("popstate", () => {
    if (isOpen() && !history.state?.[HISTORY_KEY]) show(false);
  }, { signal });

  // Esc leaves the enlarged view, after the layers above it: an evidence popup
  // takes Esc first (it prevents the default), and so does a claim shown in
  // the evidence pane (it closes on Esc; the next Esc leaves the view).
  let claimShown = false;
  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape") claimShown = isOpen() && claimPaneShown(sidebar);
  }, { capture: true, signal });
  window.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !isOpen() || event.defaultPrevented || claimShown || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea")) return;
    event.preventDefault();
    close();
  }, { signal });

  // Ctrl + wheel (a trackpad pinch arrives as one) and a two-finger pinch zoom
  // the paper around the pointer while the view is enlarged.
  let wheel = 0;
  paper.addEventListener("wheel", (event) => {
    if (!isOpen() || !event.ctrlKey) return;
    event.preventDefault();
    wheel += event.deltaY;
    if (Math.abs(wheel) < WHEEL_STEP) return;
    viewer.zoomAt(wheel < 0 ? "in" : "out", { x: event.clientX, y: event.clientY });
    wheel = 0;
  }, { passive: false, signal });
  let pinch = null;
  paper.addEventListener("touchstart", (event) => {
    pinch = isOpen() && event.touches.length === 2 ? spread(event.touches) : null;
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

  return () => {
    if (isOpen()) show(false);
    listeners.abort();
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
