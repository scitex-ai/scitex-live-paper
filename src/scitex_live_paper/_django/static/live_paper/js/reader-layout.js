// The reader's layout: the narrow-screen evidence drawer, the PDF/HTML
// manuscript tabs, the PDF theme picker, the reader height and the header
// project picker. Vanilla ES module, split out of viewer.js.

import { bindTabs } from "./claims-sidebar.js";
import { hostCover } from "../../../../_renderer/assets/host-cover.js";
import { bindWheelToPaper } from "./wheel-to-paper.js";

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

/**
 * Mark a claim in the HTML manuscript and bring it into sight (left where it
 * is when one of its places is in sight already); false when it is not printed there.
 */
function markInHtml(frame, id) {
  const doc = frame.contentDocument;
  const marks = [...(doc?.querySelectorAll("mark.lp-claim-span[data-claim-id]") ?? [])];
  const places = marks.filter((mark) => mark.dataset.claimId === id);
  if (!places.length) return false;
  for (const mark of marks) mark.toggleAttribute("data-lp-active", mark.dataset.claimId === id);
  const view = frame.contentWindow;
  const inSight = places.some((mark) => {
    const box = mark.getBoundingClientRect();
    return box.top >= 0 && box.bottom <= view.innerHeight;
  });
  // Not scrollIntoView: it would move the page around the reader, too.
  if (!inSight) view.scrollBy({ top: places[0].getBoundingClientRect().top - view.innerHeight / 2 });
  return true;
}

/**
 * The PDF and HTML tabs. `showPdf` opens the PDF; `showInHtml(id)` shows a
 * claim in the HTML manuscript when that is the open one: null when it is not
 * open, false when the claim is not printed in it.
 */
export function bindManuscriptFormats(rootEl, navigation) {
  const tabs = rootEl.querySelector(".lp-format-tabs");
  if (!tabs) return { showPdf: () => {}, showInHtml: () => null };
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
  return {
    showPdf: () => { if (pdf.hidden) pdfTab.click(); },
    showInHtml: (id) => (html.hidden ? null : markInHtml(frame, id)),
  };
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

export function bindReaderLayout(rootEl) {
  const header = rootEl.previousElementSibling;
  const shell = rootEl.closest("#main-content");
  // The shared shell keeps 65 px free for a site's header, also where there is
  // none: on the page of its own, that is an empty strip below the panes.
  const frame = rootEl.closest(".workspace-three-col");
  if (frame && frame.getBoundingClientRect().top <= 0) frame.style.maxHeight = "none";
  const watched = new Set();
  const fitReader = () => {
    const top = rootEl.getBoundingClientRect().top;
    const bottom = shell?.getBoundingClientRect().bottom;
    // The reader runs to the bottom of the window on every screen, so the
    // paper gets every pixel below the header. Whatever the host page fixes
    // over the bottom of the window (a dock, a chat button) floats over it,
    // and every line still scrolls clear: reader-pages.css pads the paper and
    // the evidence pane by --lp-host-cover. A dock that grows or shrinks
    // (minimized, expanded) is measured again.
    const host = hostCover(rootEl);
    for (const element of host.elements) {
      if (watched.has(element)) continue;
      watched.add(element);
      observer.observe(element);
    }
    rootEl.style.setProperty("--lp-host-cover", Math.ceil(host.cover) + "px");
    const visible = window.innerHeight;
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
  // The host hides or shows its chrome for the immersive contract (immersive.js).
  new MutationObserver(() => requestAnimationFrame(fitReader)).observe(document.documentElement, {
    attributes: true, attributeFilter: ["data-stx-immersive"],
  });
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

  // A wheel or touchpad scroll anywhere over the reader scrolls the paper.
  bindWheelToPaper(rootEl);

  bindPagesToggle(rootEl);

  const toggle = rootEl.querySelector(".lp-reader-evidence-toggle");
  const sidebar = rootEl.querySelector("#live-paper-claims");
  toggle.addEventListener("click", () => {
    sidebar.removeAttribute("data-document-focused");
    const open = sidebar.toggleAttribute("data-drawer-open");
    toggle.setAttribute("aria-expanded", String(open));
  });
}

/** The phone's button for the page list: it presses the list's own button. */
function bindPagesToggle(rootEl) {
  const button = rootEl.querySelector(".lp-reader-pages-toggle");
  const list = rootEl.querySelector("#live-paper-navigation");
  if (!button || !list) return;
  button.addEventListener("click", () => list.querySelector(".rpdf-nav-toggle")?.click());
  new MutationObserver(() => {
    const open = !list.hasAttribute("data-collapsed");
    const closedNow = !open && button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(open));
    // The list's own button is gone with the list: its keys come here.
    if (closedNow && getComputedStyle(button).display !== "none") button.focus();
  }).observe(list, { attributes: true, attributeFilter: ["data-collapsed", "hidden"] });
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
