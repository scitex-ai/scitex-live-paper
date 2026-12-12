const zoomScopes = new WeakMap();
let sdkBinding;

export function useSharedScopedZoom(binding) {
  sdkBinding = binding;
}
const zoomKeys = { __proto__: null, "+": "in", "=": "in", "-": "out", "0": "reset" };
/** The smallest share of a drawing's own size a fitted graph is shown at. */
const READABLE = 0.75;
/** The label height a fitted graph keeps (px), and a label's share of its node box. */
const LABEL_PX = 10;
const LABEL_SHARE = 0.32;
/** The most a drawing is enlarged past its own size to make its text legible. */
const MAX_TEXT_SCALE = 3;

/** Route zoom to the innermost registered surface at the current pointer position. */
export function bindScopedZoom(surface, zoom, signal) {
  if (!surface || signal?.aborted) return;
  if (sdkBinding) return sdkBinding(surface, zoom, signal, { keyboardOnly: true });
  const doc = surface.ownerDocument;
  let scope = zoomScopes.get(doc);
  if (!scope) {
    const listeners = new AbortController();
    scope = { handlers: new WeakMap(), count: 0, listeners };
    zoomScopes.set(doc, scope);
    let pointer;
    const listenerOptions = { capture: true, signal: listeners.signal };
    const track = (event) => { pointer = { x: event.clientX, y: event.clientY }; };
    doc.addEventListener("pointermove", track, listenerOptions);
    doc.addEventListener("pointerdown", track, listenerOptions);
    doc.addEventListener("pointerout", (event) => {
      if (event.relatedTarget === null) pointer = null;
    }, listenerOptions);
    doc.addEventListener("keydown", (event) => {
      if (event.defaultPrevented || !(event.ctrlKey || event.metaKey) ||
          event.altKey || event.isComposing) return;
      if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
      const action = zoomKeys[event.key];
      if (!action) return;
      let target = pointer === undefined ? doc.activeElement :
        pointer && doc.elementFromPoint(pointer.x, pointer.y);
      for (; target; target = target.parentElement) {
        const handler = scope.handlers.get(target);
        if (!handler) continue;
        if (handler(action, pointer) !== false) event.preventDefault();
        return;
      }
    }, listenerOptions);
  }

  scope.handlers.set(surface, zoom);
  scope.count += 1;
  signal?.addEventListener("abort", () => {
    scope.handlers.delete(surface);
    scope.count -= 1;
    if (scope.count === 0) {
      scope.listeners.abort();
      zoomScopes.delete(doc);
    }
  }, { once: true });
}

/**
 * Zoom the graph inside its own scrollable viewport, with no buttons on the
 * page: Ctrl/Cmd + + / - / 0, Ctrl + wheel and a pinch zoom it; a right-click
 * (or a long press) opens a small menu with zoom, fit and download. The graph
 * opens fitted to the viewport's width and height (`max-block-size` in CSS);
 * zoom is relative to that fit. Returns a status line for download errors.
 */
export function graphControls(viewport, signal) {
  const status = document.createElement("p");
  status.className = "lp-graph-status";
  status.setAttribute("role", "status");
  // CSSOM styles: strict-CSP hosts need no stylesheet for the controls.
  Object.assign(status.style, { margin: "0", fontSize: "0.8rem" });
  viewport.tabIndex = 0;
  viewport.setAttribute("role", "region");
  viewport.setAttribute("aria-label", "Evidence graph viewport");
  viewport.title = "Ctrl + / − / 0 to zoom · right-click for more";

  let zoom = 1;
  const factor = 1.25;
  const minimum = 0.25;
  const maximum = 6;

  function updatePan() {
    viewport.toggleAttribute("data-can-pan",
      viewport.scrollWidth > viewport.clientWidth + 1 || viewport.scrollHeight > viewport.clientHeight + 1);
  }

  /** The graph's width at zoom 1: the whole graph within the viewport. */
  function fitWidth() {
    const graph = graphElement(viewport);
    let size;
    try {
      size = graphSize(graph);
    } catch {
      return null;
    }
    const style = getComputedStyle(viewport);
    const width = viewport.clientWidth - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0);
    const limit = parseFloat(style.maxHeight);
    const height = Number.isFinite(limit)
      ? limit - (parseFloat(style.paddingTop) || 0) - (parseFloat(style.paddingBottom) || 0) : Infinity;
    if (!(width > 0)) return null;
    const fit = Math.min(width / size.width, height / size.height, 1);
    // Never smaller than legible: the drawing's smallest text (a stacked
    // box's member lines, read from the SVG) is shown at LABEL_PX or more,
    // enlarged past the drawing's own size when it is set that small, and a
    // large graph scrolls rather than shrinking to a thumbnail.
    const text = textScale(graph, size);
    if (text) return size.width * Math.max(fit, Math.min(text, MAX_TEXT_SCALE));
    // Else from its node boxes, never larger than the drawing.
    const legible = legibleScale(size);
    if (legible) return size.width * Math.min(Math.max(fit, legible), 1);
    // Without node boxes: never below READABLE of a too-tall drawing.
    const fitHeight = Math.max(height / size.height, READABLE);
    return size.width * Math.min(width / size.width, fitHeight, 1);
  }

  /** The scale at which the drawing's labels are LABEL_PX tall, from its node boxes. */
  function legibleScale(size) {
    const heights = [...viewport.querySelectorAll("button.lp-graph-node")]
      .map((button) => parseFloat(button.style.height))
      .filter((share) => share > 0)
      .map((share) => share * size.height / 100)
      .sort((a, b) => a - b);
    if (!heights.length) return null;
    const label = LABEL_SHARE * heights[heights.length >> 1];
    return label > 0 ? Math.min(1, LABEL_PX / label) : null;
  }

  /**
   * Bring the node marked `data-graph-focus` (the claim) into view at the
   * pane's right edge: a graph drawn toward its claim then shows what the
   * claim rests on to its left.
   */
  function showFocus() {
    const node = viewport.querySelector("[data-graph-focus]");
    if (!node || !viewport.hasAttribute("data-can-pan")) return;
    const view = viewport.getBoundingClientRect();
    const box = node.getBoundingClientRect();
    viewport.scrollTo({
      left: viewport.scrollLeft + box.right - view.right + 12,
      top: viewport.scrollTop + box.top - view.top - (view.height - box.height) / 2,
      behavior: "instant",
    });
  }
  viewport.addEventListener("lp-graph-focus", showFocus, { signal });

  function resize(next, resetPosition = false, point) {
    const previous = zoom;
    zoom = Math.max(minimum, Math.min(maximum, next));
    const bounds = point && viewport.getBoundingClientRect();
    const centerX = bounds ? point.x - bounds.left : viewport.clientWidth / 2;
    const centerY = bounds ? point.y - bounds.top : viewport.clientHeight / 2;
    const x = (viewport.scrollLeft + centerX) * zoom / previous - centerX;
    const y = (viewport.scrollTop + centerY) * zoom / previous - centerY;
    viewport.style.setProperty("--lp-graph-zoom", String(zoom));
    const fit = fitWidth();
    if (fit) viewport.style.setProperty("--lp-graph-width", Math.round(fit * zoom) + "px");
    viewport.scrollTo({
      left: resetPosition ? 0 : x,
      top: resetPosition ? 0 : y,
      behavior: "instant",
    });
    viewport.dataset.zoom = String(Math.round(zoom * 100));
    updatePan();
  }
  function shortcut(action, point) {
    if (action === "reset") resize(1, true);
    else resize(action === "in" ? zoom * factor : zoom / factor, false, point);
  }
  bindScopedZoom(viewport, shortcut, signal);
  resize(1);
  // A provider drawing is an <img>: fit it again once its size is known.
  const image = viewport.querySelector("img.lp-graph-image");
  if (image && !image.complete) {
    image.addEventListener("load", () => {
      resize(zoom);
      showFocus();
    }, { once: true });
  }

  // Ctrl + wheel (a trackpad pinch arrives as one) and a two-finger pinch.
  let wheel = 0;
  viewport.addEventListener("wheel", (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    wheel += event.deltaY;
    if (Math.abs(wheel) < 40) return;
    shortcut(wheel < 0 ? "in" : "out", { x: event.clientX, y: event.clientY });
    wheel = 0;
  }, { passive: false, signal });
  let pinch = null;
  const spread = (touches) => ({
    distance: Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY) || 1,
    point: { x: (touches[0].clientX + touches[1].clientX) / 2, y: (touches[0].clientY + touches[1].clientY) / 2 },
  });
  viewport.addEventListener("touchstart", (event) => {
    pinch = event.touches.length === 2 ? spread(event.touches) : null;
  }, { passive: true, signal });
  viewport.addEventListener("touchmove", (event) => {
    if (!pinch || event.touches.length !== 2) return;
    event.preventDefault();
    const now = spread(event.touches);
    const ratio = now.distance / pinch.distance;
    if (ratio < factor && ratio > 1 / factor) return;
    shortcut(ratio > 1 ? "in" : "out", now.point);
    pinch = now;
  }, { passive: false, signal });
  viewport.addEventListener("touchend", () => { pinch = null; }, { signal });

  // A drawing with stacked boxes (graph-figure.js) can open or close them all.
  const stacks = viewport.querySelector(".lp-graph-stack") ? [
    { divider: true },
    { label: "Expand all stacks", run: () => setStacks(viewport, true) },
    { label: "Collapse all", run: () => setStacks(viewport, false) },
  ] : [];
  bindGraphMenu(viewport, [
    { label: "Zoom in", shortcut: "Ctrl + +", run: () => shortcut("in") },
    { label: "Zoom out", shortcut: "Ctrl + −", run: () => shortcut("out") },
    { label: "Fit", shortcut: "Ctrl + 0", run: () => shortcut("reset") },
    ...stacks,
    { divider: true },
    { label: "Download SVG", run: () => downloadGraph(viewport, "svg", status) },
    { label: "Download PNG", run: () => downloadGraph(viewport, "png", status) },
  ], signal);

  // Refit when the pane's width changes -- not on the graph's own resizes
  // (a scrollbar appearing would otherwise refit, resize and loop).
  let paneWidth = viewport.parentElement?.clientWidth ?? 0;
  const observer = new ResizeObserver(() => {
    const width = viewport.parentElement?.clientWidth ?? 0;
    if (Math.abs(width - paneWidth) < 2) return updatePan();
    paneWidth = width;
    resize(zoom);
  });
  observer.observe(viewport.parentElement ?? viewport);
  signal?.addEventListener("abort", () => observer.disconnect(), { once: true });

  let drag;
  viewport.addEventListener("pointerdown", (event) => {
    if (event.pointerType !== "mouse" || event.button !== 0 ||
        !viewport.hasAttribute("data-can-pan") || event.target.closest('button, [role="button"], a')) return;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY,
      left: viewport.scrollLeft, top: viewport.scrollTop };
    viewport.focus({ preventScroll: true });
    viewport.setPointerCapture(event.pointerId);
    viewport.setAttribute("data-panning", "");
    event.preventDefault();
  });
  viewport.addEventListener("pointermove", (event) => {
    if (event.pointerId !== drag?.id) return;
    viewport.scrollTo({ left: drag.left + drag.x - event.clientX,
      top: drag.top + drag.y - event.clientY, behavior: "instant" });
  });
  viewport.addEventListener("lostpointercapture", () => {
    drag = null;
    viewport.removeAttribute("data-panning");
  });
  return status;
}

/** Open or close every stacked box in *viewport* (graph-figure.js listens). */
function setStacks(viewport, expanded) {
  for (const figure of viewport.querySelectorAll(".lp-graph-figure")) {
    figure.dispatchEvent(new CustomEvent("lp-graph-stacks", { detail: { expanded } }));
  }
}

async function downloadGraph(viewport, format, status) {
  status.textContent = "";
  try {
    const graph = graphElement(viewport);
    let blob;
    if (format === "svg") {
      blob = new Blob([graphSvg(graph)], { type: "image/svg+xml;charset=utf-8" });
    } else {
      const canvas = await graphCanvas(graph);
      blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    }
    if (!blob) throw new Error("Empty graph image");
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "evidence-graph." + format;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  } catch {
    status.textContent = "Graph download failed. Try again.";
  }
}

/** Long press (touch) on *element* fires the same `contextmenu` a right-click does. */
export function bindLongPress(element, signal, delay = 550) {
  let press = null;
  const cancel = () => {
    clearTimeout(press?.timer);
    press = null;
  };
  element.addEventListener("pointerdown", (event) => {
    if (event.pointerType !== "touch") return;
    cancel();
    const { clientX: x, clientY: y, target } = event;
    press = { x, y, timer: setTimeout(() => {
      press = null;
      target.dispatchEvent(new MouseEvent("contextmenu", {
        bubbles: true, cancelable: true, clientX: x, clientY: y, button: 2,
      }));
    }, delay) };
  }, { signal });
  element.addEventListener("pointermove", (event) => {
    if (press && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 10) cancel();
  }, { signal });
  for (const type of ["pointerup", "pointercancel", "pointerleave"]) {
    element.addEventListener(type, cancel, { signal });
  }
}

/** A small menu of *items* ({label, shortcut, run} or {divider}) on right-click. */
export function bindGraphMenu(viewport, items, signal) {
  let menu = null;
  const close = () => {
    menu?.remove();
    menu = null;
  };
  function open(x, y) {
    close();
    menu = document.createElement("div");
    menu.className = "lp-graph-menu";
    menu.setAttribute("role", "menu");
    menu.setAttribute("aria-label", "Evidence graph actions");
    Object.assign(menu.style, {
      position: "fixed", zIndex: "10001", minWidth: "190px", padding: "4px",
      background: "Canvas", color: "CanvasText", border: "1px solid GrayText",
      borderRadius: "8px", boxShadow: "0 6px 20px rgb(0 0 0 / 0.18)", font: "13px system-ui, sans-serif",
    });
    for (const item of items) {
      if (item.divider) {
        const line = document.createElement("hr");
        line.setAttribute("role", "separator");
        Object.assign(line.style, { border: "0", borderTop: "1px solid GrayText", margin: "4px 2px", opacity: "0.4" });
        menu.append(line);
        continue;
      }
      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "menuitem");
      Object.assign(button.style, {
        display: "flex", justifyContent: "space-between", gap: "16px", width: "100%",
        padding: "6px 8px", border: "0", borderRadius: "5px", background: "transparent",
        color: "inherit", font: "inherit", textAlign: "start", cursor: "pointer",
      });
      button.addEventListener("pointerenter", () => { button.style.background = "rgb(127 127 127 / 0.16)"; });
      button.addEventListener("pointerleave", () => { button.style.background = "transparent"; });
      const label = document.createElement("span");
      label.textContent = item.label;
      button.append(label);
      if (item.shortcut) {
        const keys = document.createElement("kbd");
        keys.textContent = item.shortcut;
        Object.assign(keys.style, { font: "inherit", opacity: "0.6" });
        button.append(keys);
      }
      button.addEventListener("click", () => {
        close();
        viewport.focus({ preventScroll: true });
        item.run();
      });
      menu.append(button);
    }
    document.body.append(menu);
    const { width, height } = menu.getBoundingClientRect();
    menu.style.left = Math.max(4, Math.min(x, innerWidth - width - 4)) + "px";
    menu.style.top = Math.max(4, Math.min(y, innerHeight - height - 4)) + "px";
    menu.querySelector("button")?.focus({ preventScroll: true });
  }
  viewport.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    open(event.clientX, event.clientY);
  }, { signal });
  viewport.addEventListener("keydown", (event) => {
    if (event.key !== "ContextMenu" && !(event.shiftKey && event.key === "F10")) return;
    event.preventDefault();
    const box = viewport.getBoundingClientRect();
    open(box.left + 8, box.top + 8);
  }, { signal });
  bindLongPress(viewport, signal);
  document.addEventListener("pointerdown", (event) => {
    if (menu && !menu.contains(event.target)) close();
  }, { capture: true, signal });
  document.addEventListener("keydown", (event) => {
    if (!menu) return;
    if (event.key === "Escape") {
      event.preventDefault();
      close();
      viewport.focus({ preventScroll: true });
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const buttons = [...menu.querySelectorAll("button")];
      const index = buttons.indexOf(document.activeElement);
      const next = (index + (event.key === "ArrowDown" ? 1 : -1) + buttons.length) % buttons.length;
      buttons[next].focus();
    }
  }, { signal });
  document.addEventListener("scroll", close, { capture: true, passive: true, signal });
  signal?.addEventListener("abort", close, { once: true });
}

/** The drawn graph inside *root*: an inline <svg>, or the <img> of a provider
 * drawing (graph-figure.js, contract 1.4.0). */
export function graphElement(root) {
  return root?.querySelector("img.lp-graph-image, svg") || null;
}

function isImage(graph) {
  return graph?.tagName === "IMG";
}

/** The SVG text of a provider drawing's data: URI. */
function imageSvg(img) {
  const comma = img.src.indexOf(",");
  const head = img.src.slice(0, comma);
  const data = img.src.slice(comma + 1);
  if (!head.endsWith(";base64")) return decodeURIComponent(data);
  const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

const textSizes = new WeakMap();

/**
 * The scale (relative to the drawing's own size) at which its smallest text
 * is LABEL_PX tall, or null when the drawing does not say. Text is read from
 * the SVG itself: `font-size` on text, or, for a drawing whose text is set as
 * glyph outlines (matplotlib, so figrecipe), each run's `scale(s -s)`, which
 * is a font size of 100·s. Sizes are in viewBox units.
 */
function textScale(graph, size) {
  if (!textSizes.has(graph)) {
    let smallest = null;
    let units = null;
    try {
      const source = isImage(graph) ? imageSvg(graph) : graph.outerHTML;
      const sizes = [
        ...[...source.matchAll(/font-size\s*[=:]\s*["']?([\d.]+)/g)].map((m) => Number(m[1])),
        ...[...source.matchAll(/scale\(([\d.]+)[ ,]+-([\d.]+)\)/g)]
          .filter((m) => m[1] === m[2]).map((m) => 100 * Number(m[1])),
      ].filter((value) => value > 0.5);
      const view = /viewBox\s*=\s*["']\s*[-\d.]+[ ,]+[-\d.]+[ ,]+([\d.]+)/.exec(source);
      if (sizes.length) smallest = Math.min(...sizes);
      units = view ? Number(view[1]) : null;
    } catch {
      smallest = null;
    }
    textSizes.set(graph, { smallest, units });
  }
  const { smallest, units } = textSizes.get(graph);
  if (!smallest) return null;
  const pxPerUnit = units ? size.width / units : 1;
  return LABEL_PX / (smallest * pxPerUnit);
}

function graphSize(svg) {
  if (isImage(svg)) {
    if (!svg.naturalWidth || !svg.naturalHeight) throw new Error("Evidence graph is not ready.");
    return { width: svg.naturalWidth, height: svg.naturalHeight };
  }
  const view = svg?.viewBox.baseVal;
  if (!view?.width || !view.height) throw new Error("Evidence graph is not ready.");
  return view;
}

function graphSvg(svg, scale = 1) {
  if (isImage(svg)) return imageSvg(svg);
  const view = graphSize(svg);
  const copy = svg.cloneNode(true);
  copy.removeAttribute("style");
  copy.setAttribute("width", Math.max(1, Math.ceil(view.width * scale)));
  copy.setAttribute("height", Math.max(1, Math.ceil(view.height * scale)));
  return new XMLSerializer().serializeToString(copy);
}

export async function graphCanvas(svg) {
  const view = graphSize(svg);
  const scale = Math.min(2, 3800 / Math.max(view.width, view.height));
  let image = svg;
  if (!isImage(svg)) {
    image = new Image();
    image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(graphSvg(svg, scale));
  }
  await image.decode();
  const canvas = document.createElement("canvas");
  // An inline SVG was re-serialised at *scale*; a provider image is scaled here.
  canvas.width = isImage(svg) ? Math.ceil(view.width * scale) : image.naturalWidth;
  canvas.height = isImage(svg) ? Math.ceil(view.height * scale) : image.naturalHeight;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Unable to render the evidence graph.");
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return canvas;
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
