import { bindPdfContextMenu as attachContextMenu } from "./pdf-provider.js";
import { PAGE } from "./pdf-viewer.js";
import { fullWindowUrl } from "./pdf-enlarge.js";
import { bindLongPress } from "../../../../_renderer/assets/graph-controls.js";
import { t } from "./i18n.js";

/** *ContextMenu* with every entry in the reader's language, Rich PDF's own ("Hand tool") too. */
function inReadersWords(ContextMenu) {
  return function WordedMenu(options) {
    return new ContextMenu({
      ...options,
      items: () => options.items()?.map((entry) => (entry.label ? { ...entry, label: t(entry.label) } : entry)),
      onOpen() {
        options.onOpen?.();
        document.querySelector(".rpdf-context-menu")?.setAttribute("aria-label", t("PDF page actions"));
      },
    });
  };
}

export function bindPdfContextMenu(ContextMenu, viewer, { commentOnPage, revealSidebar }) {
  const pdf = viewer.container;
  const stop = attachContextMenu({
    ContextMenu: inReadersWords(ContextMenu),
    container: pdf,
    scrollContainer: pdf.closest(".lp-reader-document") || pdf,
    canOpen: () => viewer.loaded,
    // The zoom entries are the reader's own (below), not the provider's: its
    // "Fit width" names what is here "Fit page" (pdf-provider.js is a copy of
    // Rich PDF's and stays byte-identical, scripts/sync-rich-pdf.py).
    items(target, point) {
      const index = [...pdf.querySelectorAll(PAGE)].indexOf(target.closest(PAGE));
      const page = index >= 0 ? index + 1 : viewer.currentPage();
      if (!page) return [];
      const note = index >= 0 && viewer.noteTarget(page, point);
      const overlay = target.closest(".lp-rich-overlay");
      const entries = [];
      if (overlay) entries.push({ label: "View claim evidence", onSelect: () => {
        revealSidebar();
        overlay.click();
      } });
      entries.push({
        label: note ? "Add note here" : "Comment on this page",
        onSelect: () => commentOnPage(page, note),
      });
      // The full-screen view has no button: it is here and on F (pdf-enlarge.js).
      const fullScreen = viewer.fullScreen;
      if (fullScreen) {
        entries.push({
          label: fullScreen.isOpen() ? "Exit full screen" : "Full screen",
          shortcut: "F",
          onSelect: () => fullScreen.toggle(),
        });
      }
      // The reader in a new window, full screen with its marks (pdf-enlarge.js).
      entries.push({
        label: "Open in new window",
        shortcut: "Shift + F",
        onSelect: () => window.open(fullWindowUrl(), "_blank", "noopener"),
      });
      // The claims pane folds to the right edge (claims-pane.js).
      const claimsPane = pdf.closest("#live-paper-root")?._lpClaimsPane;
      if (claimsPane?.available()) {
        entries.push({
          label: claimsPane.isFolded() ? "Show claims pane" : "Hide claims pane",
          shortcut: "C",
          onSelect: () => claimsPane.toggle(),
        });
      }
      const actions = readerActions(pdf.closest("#live-paper-root"));
      if (actions.length) entries.push({ kind: "divider" }, ...actions);
      const zoom = (action) => () => viewer.zoomAt(action, point);
      entries.push(
        { kind: "divider" },
        { label: "Zoom in", shortcut: "Ctrl + +", onSelect: zoom("in") },
        { label: "Zoom out", shortcut: "Ctrl + −", onSelect: zoom("out") },
        { label: "Fit page", shortcut: "Ctrl + 0", onSelect: zoom("reset") },
        { label: "Fit width", shortcut: "W", onSelect: zoom("fit-width") },
      );
      return entries;
    },
  });
  // A long press on a phone opens the same menu as a right-click.
  const touch = new AbortController();
  bindLongPress(pdf, touch.signal);
  const relay = relayStatuses(pdf.closest("#live-paper-root"));
  return () => {
    touch.abort();
    relay?.disconnect();
    stop();
  };
}

const THEMES = ["auto", "light", "dark"];
const THEME_WORD = { auto: "PDF colours: match app", light: "PDF colours: light", dark: "PDF colours: dark" };

/**
 * The reader's own actions, in the menu rather than as toolbar buttons: the
 * toolbar's controls stay in the page, out of sight, and each entry drives
 * one of them. A short note says what happened where the toolbar used to.
 */
/** "Evidence bundle" -> "evidence bundle"; an acronym ("PDF ...", "HTML ...") stays. */
function lowerFirst(text) {
  return /^[A-Z][a-z]/.test(text) ? text[0].toLowerCase() + text.slice(1) : text;
}

function readerActions(root) {
  if (!root) return [];
  const entries = [];
  const download = root.querySelector(".lp-pdf-download:not([hidden])");
  if (download) {
    entries.push({ label: "Download PDF", onSelect: () => download.querySelector("#live-paper-download-pdf")?.click() });
    // The download menu's whole files (HTML with claims, evidence bundle),
    // then its marked-up PDF exports.
    for (const control of download.querySelectorAll("a[data-single-file-download]:not([hidden]), a[data-bundle-download]:not([hidden]), button[data-pdf-export]")) {
      entries.push({
        label: t("Download {name}", { name: lowerFirst((control.querySelector(".lp-download-label") ?? control).textContent.trim()) }),
        disabled: control.disabled === true,
        onSelect: () => control.click(),
      });
    }
  }
  const theme = root.querySelector(".lp-pdf-theme-label:not([hidden]) .lp-pdf-theme");
  if (theme) {
    const next = THEMES[(THEMES.indexOf(theme.value) + 1) % THEMES.length];
    entries.push({
      label: THEME_WORD[next],
      onSelect: () => {
        theme.value = next;
        theme.dispatchEvent(new Event("change", { bubbles: true }));
      },
    });
  }
  const share = root.querySelector(".lp-share:not([hidden])");
  if (share) {
    entries.push({
      label: "Copy link",
      onSelect: () => share.querySelector("button").click(),
    });
  }
  // The repository link only: the download link (inside .lp-pdf-download) is
  // an icon with no text.
  const repository = root.querySelector(".lp-reader-actions > a.stx-button[href]");
  if (repository) {
    entries.push({ label: repository.textContent.trim(), onSelect: () => repository.click() });
  }
  return entries;
}

/**
 * The toolbar's controls are out of sight, and so are their status lines
 * ("Preparing PDF…", "Paper link copied.", an export error, "This claim is
 * unavailable…"): each new status shows as a note instead.
 */
function relayStatuses(root) {
  const toolbar = root?.querySelector(".lp-reader-actions");
  if (!toolbar) return null;
  const said = new WeakMap();
  const show = () => {
    for (const status of toolbar.querySelectorAll('[role="status"]')) {
      const text = status.textContent.trim();
      if (text && said.get(status) !== text) note(root, text);
      said.set(status, text);
    }
  };
  const observer = new MutationObserver(show);
  observer.observe(toolbar, { childList: true, characterData: true, subtree: true });
  show();
  return observer;
}

/** A brief status note at the bottom of the reader (no buttons to keep it). */
function note(root, text) {
  for (const earlier of root.querySelectorAll(":scope > .lp-reader-note")) earlier.remove();
  const shown = document.createElement("p");
  shown.className = "lp-reader-note";
  shown.setAttribute("role", "status");
  shown.textContent = text;
  root.append(shown);
  setTimeout(() => shown.remove(), 2_500);
}
