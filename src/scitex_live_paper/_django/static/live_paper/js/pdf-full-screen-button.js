// One tap to read full screen on a touch screen: a small button on the paper
// opens the reader's full-screen view (pdf-enlarge.js), which covers the
// host's header and dock, and, where the browser allows a page to (not
// iPhone Safari or in-app browsers), hides the browser's own bars too. A
// second tap, Back or Esc returns. Desktop keeps F and the right-click menu
// (pdf-full-screen-button.css shows the button only for a coarse pointer).
// Vanilla ES module.

import { t } from "./i18n.js";

const ENLARGED = "data-pdf-enlarged";

export function bindFullScreenButton(rootEl, viewer) {
  const fullScreen = viewer.fullScreen;
  const paper = rootEl.querySelector(".lp-reader-document");
  if (!fullScreen || !paper) return null;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lp-full-screen-button";
  paper.parentElement.append(button);

  const sync = () => {
    const open = fullScreen.isOpen();
    button.setAttribute("aria-label", t(open ? "Leave full screen" : "Full screen"));
    button.toggleAttribute("data-open", open);
    // Left by Back or Esc: give the browser's bars back as well.
    if (!open && document.fullscreenElement) document.exitFullscreen().catch(() => {});
  };
  new MutationObserver(sync).observe(rootEl, { attributes: true, attributeFilter: [ENLARGED] });
  sync();

  button.addEventListener("click", () => {
    if (fullScreen.isOpen()) {
      fullScreen.toggle();
      return;
    }
    fullScreen.toggle();
    const page = document.documentElement;
    if (document.fullscreenEnabled && !document.fullscreenElement && page.requestFullscreen) {
      page.requestFullscreen({ navigationUI: "hide" }).catch(() => {});
    }
  });
  return button;
}
