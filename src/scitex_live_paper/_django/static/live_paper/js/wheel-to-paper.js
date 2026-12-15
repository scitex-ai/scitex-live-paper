// A wheel or two-finger touchpad scroll anywhere over the reader scrolls the paper.
//
// The reader fills the window and the page itself no longer scrolls, so a
// scroll with the pointer over the reader's own chrome -- the app header, the
// toolbar row, the margins and gaps around the paper -- used to do nothing.
// Here such a scroll goes to the paper. A scroll over the paper, the page rail
// or the evidence pane is theirs, as is anything that scrolls itself (a menu,
// a list); a pinch (Ctrl / Cmd + wheel) zooms as before. The listeners are
// passive: nothing here waits on the page, so scrolling stays smooth.
// Vanilla ES module.

/** Pixels a wheel event asks for (line and page modes as the browser scrolls them). */
function wheelPixels(event, scroller) {
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? scroller.clientHeight : 1;
  return { top: event.deltaY * unit, left: event.deltaX * unit };
}

/** Whether *element* can itself scroll further by (dx, dy). */
function scrollsItself(element, dx, dy) {
  const style = getComputedStyle(element);
  const y = /(auto|scroll)/.test(style.overflowY) && element.scrollHeight - element.clientHeight > 1 &&
    (dy < 0 ? element.scrollTop > 0 : dy > 0 && element.scrollTop < element.scrollHeight - element.clientHeight - 1);
  const x = /(auto|scroll)/.test(style.overflowX) && element.scrollWidth - element.clientWidth > 1 &&
    (dx < 0 ? element.scrollLeft > 0 : dx > 0 && element.scrollLeft < element.scrollWidth - element.clientWidth - 1);
  return y || x;
}

export function bindWheelToPaper(rootEl) {
  const scroller = rootEl.querySelector(".lp-reader-document");
  if (!scroller) return () => {};
  const listeners = new AbortController();
  const own = [scroller, rootEl.querySelector("#live-paper-navigation"), rootEl.querySelector("#live-paper-claims")]
    .filter(Boolean);
  const onWheel = (event) => {
    if (event.ctrlKey || event.metaKey || event.defaultPrevented) return;
    const target = event.target instanceof Element ? event.target : null;
    if (!target || own.some((pane) => pane.contains(target))) return;
    // The paper is hidden (HTML tab) or not laid out yet: nothing to scroll.
    if (!scroller.offsetParent) return;
    const delta = wheelPixels(event, scroller);
    for (let node = target; node && node !== document.body; node = node.parentElement) {
      if (scrollsItself(node, delta.left, delta.top)) return;
    }
    scroller.scrollBy({ top: delta.top, left: delta.left, behavior: "instant" });
  };
  const options = { passive: true, signal: listeners.signal };
  rootEl.addEventListener("wheel", onWheel, options);
  // The app header sits just above the reader (viewer.html), outside its root.
  const header = rootEl.previousElementSibling;
  if (header?.matches("[data-stx-app-header]")) header.addEventListener("wheel", onWheel, options);
  return () => listeners.abort();
}
