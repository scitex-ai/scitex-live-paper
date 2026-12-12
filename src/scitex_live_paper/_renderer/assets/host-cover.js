// What a host page fixes over the bottom of the window (a hub's dock), and
// keeping a page clear of it: the reader (reader-layout.js) and the full
// graph page (dag.js) share this. Vanilla ES module, no dependencies.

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

/**
 * Keep *rootEl* clear of what the host page fixes over the bottom of the
 * window (a hub's dock): sets `--lp-host-cover` (px) on it for its CSS to
 * leave that much room, and measures again when the dock mounts, moves or
 * changes size (on load, when the host adds to <body>, and a little later).
 */
export function keepClearOfHost(rootEl, signal) {
  const watched = new Set();
  const observer = new ResizeObserver(() => measure());
  function measure() {
    const host = hostCover(rootEl);
    for (const element of host.elements) {
      if (watched.has(element)) continue;
      watched.add(element);
      observer.observe(element);
    }
    rootEl.style.setProperty("--lp-host-cover", Math.ceil(host.cover) + "px");
  }
  window.addEventListener("resize", measure, { signal });
  window.addEventListener("load", measure, { once: true, signal });
  let pending = 0;
  const mutations = new MutationObserver(() => {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(measure);
  });
  mutations.observe(rootEl.ownerDocument.body, { childList: true });
  const timers = [setTimeout(measure, 1_500), setTimeout(measure, 4_000)];
  measure();
  signal?.addEventListener("abort", () => {
    observer.disconnect();
    mutations.disconnect();
    timers.forEach(clearTimeout);
  }, { once: true });
}
