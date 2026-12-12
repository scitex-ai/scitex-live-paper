import { bindPdfContextMenu as attachContextMenu } from "./pdf-provider.js";
import { PAGE } from "./pdf-viewer.js";
import { bindLongPress } from "../../../../_renderer/assets/graph-controls.js";

export function bindPdfContextMenu(ContextMenu, viewer, { commentOnPage, revealSidebar }) {
  const pdf = viewer.container;
  const stop = attachContextMenu({
    ContextMenu,
    container: pdf,
    scrollContainer: pdf.closest(".lp-reader-document") || pdf,
    canOpen: () => viewer.loaded,
    zoom: (action, point) => viewer.zoomAt(action, point),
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
      return entries;
    },
  });
  // A long press on a phone opens the same menu as a right-click.
  const touch = new AbortController();
  bindLongPress(pdf, touch.signal);
  return () => {
    touch.abort();
    stop();
  };
}
