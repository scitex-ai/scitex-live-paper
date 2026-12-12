// The reader's layout: the narrow-screen evidence drawer, the PDF/HTML
// manuscript tabs, the PDF theme picker, the reader height and the header
// project picker. Vanilla ES module, split out of viewer.js.

import { bindTabs } from "./claims-sidebar.js";

/** The reader's single-column layout (viewer.css: @container max-width 750px). */
export function isNarrowReader(rootEl) {
  const style = getComputedStyle(rootEl);
  const width = rootEl.clientWidth - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0);
  return width <= 750;
}

export function showEvidenceDrawer(rootEl) {
  const toggle = rootEl.querySelector(".lp-reader-evidence-toggle");
  if (getComputedStyle(toggle).display !== "none" && toggle.getAttribute("aria-expanded") === "false") {
    toggle.click();
  }
}

export function hideEvidenceDrawer(rootEl) {
  const toggle = rootEl.querySelector(".lp-reader-evidence-toggle");
  if (getComputedStyle(toggle).display === "none") return null;
  const sidebar = rootEl.querySelector("#live-paper-claims");
  sidebar.removeAttribute("data-drawer-open");
  sidebar.setAttribute("data-document-focused", "");
  toggle.setAttribute("aria-expanded", "false");
  return toggle;
}

export function bindManuscriptFormats(rootEl, navigation) {
  const tabs = rootEl.querySelector(".lp-format-tabs");
  if (!tabs) return () => {};
  const pdfTab = tabs.querySelector("#lp-format-pdf");
  const pdf = rootEl.querySelector("#lp-format-panel-pdf");
  const html = rootEl.querySelector("#lp-format-panel-html");
  const frame = html.querySelector("iframe");
  bindTabs(tabs, (selected) => {
    const showPdf = selected === pdfTab;
    rootEl.dataset.manuscriptFormat = showPdf ? "pdf" : "html";
    pdf.hidden = navigation.hidden = !showPdf;
    html.hidden = showPdf;
    if (!showPdf) {
      hideEvidenceDrawer(rootEl);
      if (!frame.hasAttribute("src")) frame.src = frame.dataset.src;
    }
  });
  window.addEventListener("message", (event) => {
    if (html.hidden || event.origin !== location.origin || event.source !== frame.contentWindow ||
        typeof event.data?.id !== "string") return;
    if (event.data.type === "live-paper:html-claim") {
      rootEl.dispatchEvent(new CustomEvent("live-paper:claim", { detail: { id: event.data.id } }));
    } else if (event.data.type === "live-paper:html-figure") {
      // A figure thumbnail in the HTML manuscript: the figure port shows it
      // with its provenance (the same popup as a figure region in the PDF).
      rootEl.dispatchEvent(new CustomEvent("live-paper:evidence-request", {
        detail: { port: "figure", target: event.data.id },
      }));
    }
  });
  return () => { if (pdf.hidden) pdfTab.click(); };
}

export function bindPdfTheme(rootEl) {
  const picker = rootEl.querySelector(".lp-pdf-theme");
  const key = "live-paper.pdf-theme";
  let saved;
  try {
    saved = localStorage.getItem(key);
  } catch { /* Embedded readers can have storage disabled. */ }
  if (saved === "light" || saved === "dark") picker.value = saved;
  rootEl.dataset.pdfTheme = picker.value;
  picker.closest("label").hidden = false;
  picker.addEventListener("change", () => {
    rootEl.dataset.pdfTheme = picker.value;
    try {
      localStorage.setItem(key, picker.value);
    } catch { /* The displayed preference still applies for this session. */ }
  });
}

/** The bottom band of the window searched for host overlays, in px. */
const BAND = 120;

/**
 * The host's fixed elements (outside the reader) over the bottom of the
 * window across the reader's width -- a dock that floats a few px above the
 * edge included -- and how far up they reach, in px: `{cover, elements}`.
 * The cover is at most a quarter of the window, so a full-page overlay never
 * squeezes the reader away.
 */
export function hostCover(rootEl) {
  const box = rootEl.getBoundingClientRect();
  const doc = rootEl.ownerDocument;
  const elements = new Set();
  let cover = 0;
  for (let y = window.innerHeight - 2; y > window.innerHeight - BAND; y -= 12) {
    for (const fraction of [0.05, 0.25, 0.5, 0.75, 0.95]) {
      const x = box.left + box.width * fraction;
      for (const element of doc.elementsFromPoint?.(x, y) ?? []) {
        if (rootEl.contains(element) || element.contains(rootEl)) continue;
        const fixed = fixedAncestor(element);
        if (!fixed || fixed.contains(rootEl) || elements.has(fixed)) continue;
        elements.add(fixed);
        const rect = fixed.getBoundingClientRect();
        // Only what sits at the bottom: not a full-height side panel.
        if (rect.top > window.innerHeight / 2) cover = Math.max(cover, window.innerHeight - rect.top);
      }
    }
  }
  return { cover: Math.min(cover, window.innerHeight / 4), elements };
}

function fixedAncestor(element) {
  for (let node = element; node && node.nodeType === 1; node = node.parentElement) {
    const position = getComputedStyle(node).position;
    if (position === "fixed" || position === "sticky") return node;
  }
  return null;
}

export function bindReaderLayout(rootEl) {
  const header = rootEl.previousElementSibling;
  const shell = rootEl.closest("#main-content");
  const watched = new Set();
  const fitReader = () => {
    const top = rootEl.getBoundingClientRect().top;
    const bottom = shell?.getBoundingClientRect().bottom;
    // End above whatever the host page fixes over the bottom of the window (a
    // dock, a chat button), so the paper's last lines are never covered; a
    // dock that grows or shrinks (minimized, expanded) is measured again.
    const host = hostCover(rootEl);
    for (const element of host.elements) {
      if (watched.has(element)) continue;
      watched.add(element);
      observer.observe(element);
    }
    const visible = window.innerHeight - host.cover;
    const height = Math.floor(Math.min(bottom ?? visible, visible) - top);
    if (height > 0) rootEl.style.setProperty("--lp-reader-height", height + "px");
    // The workspace's own height (below the toolbar and banners), which the
    // narrow-screen claim sheet takes a share of (reader-pages.css).
    const workspace = rootEl.querySelector(".lp-reader-workspace");
    if (workspace && height > 0) {
      const above = workspace.getBoundingClientRect().top - top;
      const below = parseFloat(getComputedStyle(rootEl).paddingBottom) || 0;
      rootEl.style.setProperty("--lp-workspace-height", Math.max(0, height - above - below) + "px");
    }
  };
  const observer = new ResizeObserver(fitReader);
  if (shell) observer.observe(shell);
  if (header) observer.observe(header);
  // Banners above the workspace appear after boot and move its top.
  const workspace = rootEl.querySelector(".lp-reader-workspace");
  if (workspace) observer.observe(workspace);
  window.addEventListener("resize", fitReader);
  fitReader();
  // A host's dock mounts after the reader: measure again once it is there --
  // on load, when the host adds to <body>, and once more a little later.
  window.addEventListener("load", fitReader, { once: true });
  let pending = 0;
  new MutationObserver(() => {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(fitReader);
  }).observe(rootEl.ownerDocument.body, { childList: true });
  setTimeout(fitReader, 1_500);
  setTimeout(fitReader, 4_000);

  const toggle = rootEl.querySelector(".lp-reader-evidence-toggle");
  const sidebar = rootEl.querySelector("#live-paper-claims");
  toggle.addEventListener("click", () => {
    sidebar.removeAttribute("data-document-focused");
    const open = sidebar.toggleAttribute("data-drawer-open");
    toggle.setAttribute("aria-expanded", String(open));
  });
}

/**
 * Move the server-rendered project picker (`[data-stx-project-picker]`)
 * into the AppHeader's canonical slot. The header component mounts on
 * DOMContentLoaded — after this module runs — so move immediately
 * when the slot already exists, otherwise once via MutationObserver.
 */
export function movePickerIntoHeaderSlot(rootEl) {
  // The Django template places the picker in the header immediately
  // before the viewer main, not inside that main. Keep placement scoped
  // to this leaf header so an embedded viewer cannot move a host picker.
  const headerRoot = rootEl.previousElementSibling;
  if (!headerRoot?.matches("[data-stx-app-header]")) return;
  const picker = headerRoot.querySelector("[data-stx-project-picker]");
  if (!picker) return;
  const move = () => {
    const slot = headerRoot.querySelector(".stx-app-header__slot--project-selector");
    if (picker && slot && picker.parentElement !== slot) {
      slot.appendChild(picker);
      return true;
    }
    return Boolean(picker && slot);
  };
  if (move()) return;
  const observer = new MutationObserver(() => {
    if (move()) observer.disconnect();
  });
  observer.observe(headerRoot, { childList: true, subtree: true });
}
