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
 *
 * Every exported page loads this module, so it also shows the page's times in
 * the reader's own zone: `<time datetime>`, and the day a line with
 * `data-lp-at` ends with (the live reader's js/local-time.js does the same).
 */

/** {day, stamp} of an ISO time in the reader's zone; null for a day alone or for no time. */
function localMoment(iso) {
  const at = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(iso ?? "") ? new Date(iso) : null;
  if (!at || Number.isNaN(at.getTime())) return null;
  const two = (n) => String(n).padStart(2, "0");
  const day = `${at.getFullYear()}-${two(at.getMonth() + 1)}-${two(at.getDate())}`;
  return { day, stamp: `${day} ${two(at.getHours())}:${two(at.getMinutes())}` };
}

function localDay(text, iso) {
  const place = text.lastIndexOf(iso.slice(0, 10));
  const local = localMoment(iso);
  return local && place >= 0 ? text.slice(0, place) + local.day + text.slice(place + 10) : text;
}

function showLocalTimes() {
  for (const time of document.querySelectorAll("time[datetime]:not([data-lp-at])")) {
    time.textContent = localMoment(time.dateTime)?.stamp ?? time.textContent;
  }
  for (const line of document.querySelectorAll("[data-lp-at]")) {
    const text = [...line.childNodes].findLast((node) => node.nodeType === 3 && node.data.trim());
    if (text) text.data = localDay(text.data, line.dataset.lpAt);
  }
  const version = document.querySelector("[data-lp-paper-version][data-lp-at]");
  if (version) document.title = localDay(document.title, version.dataset.lpAt);
}

// The hub reader has its own (js/local-time.js).
if (!document.getElementById("live-paper-root")) {
  showLocalTimes();
  // A claim's panel is written when it is opened (viewer.js).
  window.LivePaperLocalStamp = (iso) => localMoment(iso)?.stamp ?? iso;
}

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
