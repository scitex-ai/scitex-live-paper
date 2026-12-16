/**
 * The reader's drop-down menus (`<details data-lp-menu>`) close the way menus
 * do: on a click or tap anywhere outside them, on Escape, and when focus
 * leaves them -- one rule for every menu, so none behaves differently.
 *
 * Outside presses are seen as `pointerdown` in the capture phase on the
 * window, before any widget below (the PDF pages, the claims pane) can stop
 * the event. A press inside an embedded frame never reaches this document at
 * all; it moves focus into the frame, which blurs this window -- that closes
 * the menus too. Opening one menu closes the others.
 */

const OPEN_MENUS = "details[data-lp-menu][open]";

export function bindMenus(doc = document) {
  const view = doc.defaultView;
  if (!view || view.__lpMenusBound) return;
  view.__lpMenusBound = true;

  function closeAll(except = null) {
    for (const menu of doc.querySelectorAll(OPEN_MENUS)) {
      if (menu !== except) menu.open = false;
    }
  }

  view.addEventListener("pointerdown", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    closeAll(target?.closest("details[data-lp-menu]") ?? null);
  }, true);

  view.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const menus = doc.querySelectorAll(OPEN_MENUS);
    if (!menus.length) return;
    event.preventDefault();
    // Focus goes back to the menu's button, as after any menu closes by key.
    for (const menu of menus) {
      menu.open = false;
      menu.querySelector(":scope > summary")?.focus({ preventScroll: true });
    }
  }, true);

  // Focus moving into a frame (a press there), or to another window.
  view.addEventListener("blur", () => closeAll());

  // Tabbing out of a menu closes it.
  doc.addEventListener("focusin", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    closeAll(target?.closest("details[data-lp-menu]") ?? null);
  });

  // One menu at a time.
  doc.addEventListener("toggle", (event) => {
    const menu = event.target;
    if (menu instanceof Element && menu.matches(OPEN_MENUS)) closeAll(menu);
  }, true);
}
