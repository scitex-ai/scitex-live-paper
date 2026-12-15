/**
 * Companion for the canonical SDK AppHeader (header-parity).
 *
 * The SDK `app-header.js` auto-mounts on DOMContentLoaded: it finds
 * `[data-stx-app-header]` and builds the `<header class="stx-app-header">`
 * row (title span, version badge, project slot, actions). This module —
 * loaded AFTER it — moves the page's own identity into the canonical
 * project slot once the slot exists, in this order:
 *
 *   1. the static project label (`[data-lp-static-project]`; the static
 *      export has no project provider, so it is plain text, no picker);
 *   2. the paper's own version (`[data-lp-paper-version]`), so the paper's
 *      name and its version read together. The hub reader loads this
 *      module too: there the SDK has already put the project picker in the
 *      slot, and the version goes after it.
 *
 * When the page carries neither there is nothing to move.
 */

const SLOTTED = ["[data-lp-static-project]", "[data-lp-paper-version]"];

function moveIntoSlot(root) {
  const doc = root.ownerDocument || document;
  const items = SLOTTED.map((selector) => root.querySelector(selector)).filter(
    Boolean,
  );
  if (!items.length) return true;
  const slot = root.querySelector(".stx-app-header__slot--project-selector") ||
    doc.querySelector(".stx-app-header__slot--project-selector");
  if (!slot) return false;
  for (const item of items) {
    if (item.parentElement !== slot) slot.appendChild(item);
  }
  return true;
}

for (const root of document.querySelectorAll("[data-stx-app-header]")) {
  if (moveIntoSlot(root)) continue;
  const observer = new MutationObserver(() => {
    if (moveIntoSlot(root)) observer.disconnect();
  });
  observer.observe(root.ownerDocument.documentElement, {
    childList: true,
    subtree: true,
  });
}
