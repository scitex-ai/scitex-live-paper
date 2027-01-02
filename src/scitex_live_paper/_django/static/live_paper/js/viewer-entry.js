/* GENERATED from viewer.js: npm run build:frontend. Do not edit. */

// src/scitex_live_paper/_renderer/assets/graph-controls.js
var zoomScopes = /* @__PURE__ */ new WeakMap();
var sdkBinding;
function useSharedScopedZoom(binding) {
  sdkBinding = binding;
}
var zoomKeys = { __proto__: null, "+": "in", "=": "in", "-": "out", "0": "reset" };
var READABLE = 0.75;
var LABEL_PX = 10;
var LABEL_SHARE = 0.32;
var MAX_TEXT_SCALE = 3;
function bindScopedZoom(surface, zoom, signal) {
  if (!surface || signal?.aborted) return;
  if (sdkBinding) return sdkBinding(surface, zoom, signal, { keyboardOnly: true });
  const doc = surface.ownerDocument;
  let scope = zoomScopes.get(doc);
  if (!scope) {
    const listeners = new AbortController();
    scope = { handlers: /* @__PURE__ */ new WeakMap(), count: 0, listeners };
    zoomScopes.set(doc, scope);
    let pointer;
    const listenerOptions = { capture: true, signal: listeners.signal };
    const track = (event) => {
      pointer = { x: event.clientX, y: event.clientY };
    };
    doc.addEventListener("pointermove", track, listenerOptions);
    doc.addEventListener("pointerdown", track, listenerOptions);
    doc.addEventListener("pointerout", (event) => {
      if (event.relatedTarget === null) pointer = null;
    }, listenerOptions);
    doc.addEventListener("keydown", (event) => {
      if (event.defaultPrevented || !(event.ctrlKey || event.metaKey) || event.altKey || event.isComposing) return;
      if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
      const action = zoomKeys[event.key];
      if (!action) return;
      let target = pointer === void 0 ? doc.activeElement : pointer && doc.elementFromPoint(pointer.x, pointer.y);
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
function graphControls(viewport, signal, say = (text2) => text2) {
  const status = document.createElement("p");
  status.className = "lp-graph-status";
  status.setAttribute("role", "status");
  Object.assign(status.style, { margin: "0", fontSize: "0.8rem" });
  viewport.tabIndex = 0;
  viewport.setAttribute("role", "region");
  viewport.setAttribute("aria-label", say("Evidence graph viewport"));
  viewport.title = say("Ctrl + / \u2212 / 0 to zoom \xB7 right-click for more");
  let zoom = 1;
  const factor = 1.25;
  const minimum = 0.25;
  const maximum = 6;
  function updatePan() {
    viewport.toggleAttribute(
      "data-can-pan",
      viewport.scrollWidth > viewport.clientWidth + 1 || viewport.scrollHeight > viewport.clientHeight + 1
    );
  }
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
    const height = Number.isFinite(limit) ? limit - (parseFloat(style.paddingTop) || 0) - (parseFloat(style.paddingBottom) || 0) : Infinity;
    if (!(width > 0)) return null;
    const fit2 = Math.min(width / size.width, height / size.height, 1);
    const text2 = textScale(graph, size);
    if (text2) return size.width * Math.max(fit2, Math.min(text2, MAX_TEXT_SCALE));
    const legible = legibleScale(size);
    if (legible) return size.width * Math.min(Math.max(fit2, legible), 1);
    const fitHeight = Math.max(height / size.height, READABLE);
    return size.width * Math.min(width / size.width, fitHeight, 1);
  }
  function legibleScale(size) {
    const heights = [...viewport.querySelectorAll("button.lp-graph-node")].map((button) => parseFloat(button.style.height)).filter((share) => share > 0).map((share) => share * size.height / 100).sort((a, b) => a - b);
    if (!heights.length) return null;
    const label = LABEL_SHARE * heights[heights.length >> 1];
    return label > 0 ? Math.min(1, LABEL_PX / label) : null;
  }
  function showFocus() {
    const node = viewport.querySelector("[data-graph-focus]");
    if (!node || !viewport.hasAttribute("data-can-pan")) return;
    const view = viewport.getBoundingClientRect();
    const box = node.getBoundingClientRect();
    viewport.scrollTo({
      left: viewport.scrollLeft + box.right - view.right + 12,
      top: viewport.scrollTop + box.top - view.top - (view.height - box.height) / 2,
      behavior: "instant"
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
    const fit2 = fitWidth();
    if (fit2) viewport.style.setProperty("--lp-graph-width", Math.round(fit2 * zoom) + "px");
    viewport.scrollTo({
      left: resetPosition ? 0 : x,
      top: resetPosition ? 0 : y,
      behavior: "instant"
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
  const image = viewport.querySelector("img.lp-graph-image");
  if (image && !image.complete) {
    image.addEventListener("load", () => {
      resize(zoom);
      showFocus();
    }, { once: true });
  }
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
  const spread2 = (touches) => ({
    distance: Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY) || 1,
    point: { x: (touches[0].clientX + touches[1].clientX) / 2, y: (touches[0].clientY + touches[1].clientY) / 2 }
  });
  viewport.addEventListener("touchstart", (event) => {
    pinch = event.touches.length === 2 ? spread2(event.touches) : null;
  }, { passive: true, signal });
  viewport.addEventListener("touchmove", (event) => {
    if (!pinch || event.touches.length !== 2) return;
    event.preventDefault();
    const now = spread2(event.touches);
    const ratio = now.distance / pinch.distance;
    if (ratio < factor && ratio > 1 / factor) return;
    shortcut(ratio > 1 ? "in" : "out", now.point);
    pinch = now;
  }, { passive: false, signal });
  viewport.addEventListener("touchend", () => {
    pinch = null;
  }, { signal });
  const stacks = viewport.querySelector(".lp-graph-stack") ? [
    { divider: true },
    { label: say("Expand all stacks"), run: () => setStacks(viewport, true) },
    { label: say("Collapse all"), run: () => setStacks(viewport, false) }
  ] : [];
  bindGraphMenu(viewport, [
    { label: say("Zoom in"), shortcut: "Ctrl + +", run: () => shortcut("in") },
    { label: say("Zoom out"), shortcut: "Ctrl + \u2212", run: () => shortcut("out") },
    { label: say("Fit"), shortcut: "Ctrl + 0", run: () => shortcut("reset") },
    ...stacks,
    { divider: true },
    { label: say("Download SVG"), run: () => downloadGraph(viewport, "svg", status) },
    { label: say("Download PNG"), run: () => downloadGraph(viewport, "png", status) }
  ], signal);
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
    if (event.pointerType !== "mouse" || event.button !== 0 || !viewport.hasAttribute("data-can-pan") || event.target.closest('button, [role="button"], a')) return;
    drag = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      left: viewport.scrollLeft,
      top: viewport.scrollTop
    };
    viewport.focus({ preventScroll: true });
    viewport.setPointerCapture(event.pointerId);
    viewport.setAttribute("data-panning", "");
    event.preventDefault();
  });
  viewport.addEventListener("pointermove", (event) => {
    if (event.pointerId !== drag?.id) return;
    viewport.scrollTo({
      left: drag.left + drag.x - event.clientX,
      top: drag.top + drag.y - event.clientY,
      behavior: "instant"
    });
  });
  viewport.addEventListener("lostpointercapture", () => {
    drag = null;
    viewport.removeAttribute("data-panning");
  });
  return status;
}
function setStacks(viewport, expanded) {
  for (const figure of viewport.querySelectorAll(".lp-graph-figure")) {
    figure.dispatchEvent(new CustomEvent("lp-graph-stacks", { detail: { expanded } }));
  }
}
async function downloadGraph(viewport, format2, status) {
  status.textContent = "";
  try {
    const graph = graphElement(viewport);
    let blob;
    if (format2 === "svg") {
      blob = new Blob([graphSvg(graph)], { type: "image/svg+xml;charset=utf-8" });
    } else {
      const canvas = await graphCanvas(graph);
      blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    }
    if (!blob) throw new Error("Empty graph image");
    const url = URL.createObjectURL(blob);
    const link2 = document.createElement("a");
    link2.href = url;
    link2.download = "evidence-graph." + format2;
    link2.click();
    setTimeout(() => URL.revokeObjectURL(url), 3e4);
  } catch {
    status.textContent = "Graph download failed. Try again.";
  }
}
function bindLongPress(element2, signal, delay = 550) {
  let press = null;
  const cancel = () => {
    clearTimeout(press?.timer);
    press = null;
  };
  element2.addEventListener("pointerdown", (event) => {
    if (event.pointerType !== "touch") return;
    cancel();
    const { clientX: x, clientY: y, target } = event;
    press = { x, y, timer: setTimeout(() => {
      press = null;
      target.dispatchEvent(new MouseEvent("contextmenu", {
        bubbles: true,
        cancelable: true,
        clientX: x,
        clientY: y,
        button: 2
      }));
    }, delay) };
  }, { signal });
  element2.addEventListener("pointermove", (event) => {
    if (press && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 10) cancel();
  }, { signal });
  for (const type of ["pointerup", "pointercancel", "pointerleave"]) {
    element2.addEventListener(type, cancel, { signal });
  }
}
function bindGraphMenu(viewport, items, signal) {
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
      position: "fixed",
      zIndex: "10001",
      minWidth: "190px",
      padding: "4px",
      background: "Canvas",
      color: "CanvasText",
      border: "1px solid GrayText",
      borderRadius: "8px",
      boxShadow: "0 6px 20px rgb(0 0 0 / 0.18)",
      font: "13px system-ui, sans-serif"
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
        display: "flex",
        justifyContent: "space-between",
        gap: "16px",
        width: "100%",
        padding: "6px 8px",
        border: "0",
        borderRadius: "5px",
        background: "transparent",
        color: "inherit",
        font: "inherit",
        textAlign: "start",
        cursor: "pointer"
      });
      button.addEventListener("pointerenter", () => {
        button.style.background = "rgb(127 127 127 / 0.16)";
      });
      button.addEventListener("pointerleave", () => {
        button.style.background = "transparent";
      });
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
function graphElement(root2) {
  return root2?.querySelector("img.lp-graph-image, svg") || null;
}
function isImage(graph) {
  return graph?.tagName === "IMG";
}
function imageSvg(img) {
  const comma = img.src.indexOf(",");
  const head = img.src.slice(0, comma);
  const data = img.src.slice(comma + 1);
  if (!head.endsWith(";base64")) return decodeURIComponent(data);
  const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}
var textSizes = /* @__PURE__ */ new WeakMap();
function textScale(graph, size) {
  if (!textSizes.has(graph)) {
    let smallest2 = null;
    let units2 = null;
    try {
      const source = isImage(graph) ? imageSvg(graph) : graph.outerHTML;
      const sizes = [
        ...[...source.matchAll(/font-size\s*[=:]\s*["']?([\d.]+)/g)].map((m) => Number(m[1])),
        ...[...source.matchAll(/scale\(([\d.]+)[ ,]+-([\d.]+)\)/g)].filter((m) => m[1] === m[2]).map((m) => 100 * Number(m[1]))
      ].filter((value) => value > 0.5);
      const view = /viewBox\s*=\s*["']\s*[-\d.]+[ ,]+[-\d.]+[ ,]+([\d.]+)/.exec(source);
      if (sizes.length) smallest2 = Math.min(...sizes);
      units2 = view ? Number(view[1]) : null;
    } catch {
      smallest2 = null;
    }
    textSizes.set(graph, { smallest: smallest2, units: units2 });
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
async function graphCanvas(svg) {
  const view = graphSize(svg);
  const scale = Math.min(2, 3800 / Math.max(view.width, view.height));
  let image = svg;
  if (!isImage(svg)) {
    image = new Image();
    image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(graphSvg(svg, scale));
  }
  await image.decode();
  const canvas = document.createElement("canvas");
  canvas.width = isImage(svg) ? Math.ceil(view.width * scale) : image.naturalWidth;
  canvas.height = isImage(svg) ? Math.ceil(view.height * scale) : image.naturalHeight;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Unable to render the evidence graph.");
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return canvas;
}

// src/scitex_live_paper/_renderer/assets/sdk-header-slot.js
function localMoment(iso) {
  const at = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(iso ?? "") ? new Date(iso) : null;
  if (!at || Number.isNaN(at.getTime())) return null;
  const two2 = (n) => String(n).padStart(2, "0");
  const day = `${at.getFullYear()}-${two2(at.getMonth() + 1)}-${two2(at.getDate())}`;
  return { day, stamp: `${day} ${two2(at.getHours())}:${two2(at.getMinutes())}` };
}
function localDay(text2, iso) {
  const place = text2.lastIndexOf(iso.slice(0, 10));
  const local = localMoment(iso);
  return local && place >= 0 ? text2.slice(0, place) + local.day + text2.slice(place + 10) : text2;
}
function showLocalTimes() {
  for (const time of document.querySelectorAll("time[datetime]:not([data-lp-at])")) {
    time.textContent = localMoment(time.dateTime)?.stamp ?? time.textContent;
  }
  for (const line of document.querySelectorAll("[data-lp-at]")) {
    const text2 = [...line.childNodes].findLast((node) => node.nodeType === 3 && node.data.trim());
    if (text2) text2.data = localDay(text2.data, line.dataset.lpAt);
  }
  const version = document.querySelector("[data-lp-paper-version][data-lp-at]");
  if (version) document.title = localDay(document.title, version.dataset.lpAt);
}
if (!document.getElementById("live-paper-root")) {
  showLocalTimes();
  window.LivePaperLocalStamp = (iso) => localMoment(iso)?.stamp ?? iso;
}
var SLOTTED = ["[data-lp-static-project]", "[data-lp-paper-version]"];
function moveIntoSlot(root2) {
  const doc = root2.ownerDocument || document;
  const items = SLOTTED.map((selector) => root2.querySelector(selector)).filter(
    Boolean
  );
  if (!items.length) return true;
  const slot = root2.querySelector(".stx-app-header__slot--project-selector") || doc.querySelector(".stx-app-header__slot--project-selector");
  if (!slot) return false;
  for (const item of items) {
    if (item.parentElement !== slot) slot.appendChild(item);
  }
  return true;
}
for (const root2 of document.querySelectorAll("[data-stx-app-header]")) {
  if (moveIntoSlot(root2)) continue;
  const observer = new MutationObserver(() => {
    if (moveIntoSlot(root2)) observer.disconnect();
  });
  observer.observe(root2.ownerDocument.documentElement, {
    childList: true,
    subtree: true
  });
}

// src/scitex_live_paper/_django/static/live_paper/js/_utils.js
function normalizeBase(base) {
  if (!base.endsWith("/")) base += "/";
  return base;
}
function withBundleContext(url, pageHref = globalThis.location?.href) {
  if (!pageHref) return url;
  const page = new URL(pageHref);
  const target = new URL(url, page);
  if (target.origin !== page.origin) return url;
  for (const key of ["project", "working_dir"]) {
    if (!target.searchParams.has(key) && page.searchParams.has(key)) {
      target.searchParams.set(key, page.searchParams.get(key));
    }
  }
  return target.href;
}
async function fetchJson(url) {
  const res = await fetch(withBundleContext(url));
  const text2 = await res.text();
  try {
    return JSON.parse(text2);
  } catch (_err) {
    throw new Error("HTTP " + res.status + ": " + text2.slice(0, 200));
  }
}
async function fetchOrNull(url) {
  try {
    const res = await fetch(withBundleContext(url));
    if (!res.ok) return null;
    return await res.json();
  } catch (_err) {
    return null;
  }
}
function hideLoading(rootEl) {
  const scope = rootEl || document;
  const loading = scope.querySelector ? scope.querySelector("#live-paper-loading") : document.getElementById("live-paper-loading");
  if (loading) loading.hidden = true;
}
function setStatus(payload) {
  hideLoading();
  const header = document.getElementById("live-paper-bundle-header");
  if (!header || !payload?.error) return;
  header.hidden = false;
  header.className = "lp-bundle-header lp-bundle-error";
  header.textContent = "Couldn't load manuscript information: " + payload.error;
}
function ensurePdfContainer(rootEl) {
  let host = document.getElementById("live-paper-pdf");
  if (!host) {
    host = document.createElement("div");
    host.id = "live-paper-pdf";
    host.className = "live-paper-pdf";
    rootEl.appendChild(host);
  }
  return host;
}
function ensureClaimsSidebar(rootEl) {
  let host = document.getElementById("live-paper-claims");
  if (!host) {
    host = document.createElement("aside");
    host.id = "live-paper-claims";
    host.className = "live-paper-claims";
    rootEl.appendChild(host);
  }
  host.hidden = false;
  return host;
}
function renderError(message) {
  const container = document.getElementById("live-paper-bundle-info");
  if (container) {
    container.textContent = JSON.stringify({ error: message }, null, 2);
  }
}
function cssEscape(value) {
  if (typeof CSS !== "undefined" && typeof CSS.escape === "function") {
    return CSS.escape(value);
  }
  return String(value).replace(/(["\\])/g, "\\$1");
}

// src/scitex_live_paper/_django/static/live_paper/js/i18n.js
var JA = {
  // Panes and tabs
  "Selected claim": "\u9078\u3093\u3060\u6570\u5024",
  "All claims": "\u3059\u3079\u3066\u306E\u6570\u5024",
  "All claims ({n})": "\u3059\u3079\u3066\u306E\u6570\u5024\uFF08{n}\uFF09",
  "Comments": "\u30B3\u30E1\u30F3\u30C8",
  "Claim evidence": "\u6570\u5024\u306E\u6839\u62E0",
  "Evidence": "\u6839\u62E0",
  "Paper version:": "\u8A18\u4E8B\u306E\u7248\uFF1A",
  "Select a highlight or a claim to see its evidence.": "\u8272\u306E\u4ED8\u3044\u305F\u6570\u5024\u304B\u4E00\u89A7\u306E\u884C\u3092\u9078\u3076\u3068\u3001\u305D\u306E\u6839\u62E0\u304C\u51FA\u307E\u3059\u3002",
  "Search claims": "\u6570\u5024\u3092\u691C\u7D22",
  "Claim type": "\u6570\u5024\u306E\u7A2E\u985E",
  "Claim key": "\u8272\u306E\u898B\u65B9",
  "What the marks on the PDF mean": "PDF \u306E\u8272\u306E\u610F\u5473",
  // The Key (four states) and kinds
  "Verified: matches its source": "\u78BA\u8A8D\u6E08\u307F\uFF1A\u5143\u8CC7\u6599\u3068\u4E00\u81F4",
  "Suspect: not confirmed yet (registered, or no registered source)": "\u672A\u78BA\u8A8D\uFF1A\u307E\u3060\u78BA\u304B\u3081\u3089\u308C\u3066\u3044\u306A\u3044",
  "Failed: mismatch with, or missing, its source": "\u4E0D\u4E00\u81F4\uFF1A\u5143\u8CC7\u6599\u3068\u9055\u3046\u3001\u307E\u305F\u306F\u5143\u8CC7\u6599\u304C\u306A\u3044",
  "Exception: declared outside the auto-verification chain": "\u5BFE\u8C61\u5916\uFF1A\u81EA\u52D5\u78BA\u8A8D\u306E\u5916\u3068\u5BA3\u8A00\u3055\u308C\u305F\u3082\u306E",
  "Value or sentence": "\u6570\u5024\u30FB\u6587",
  "Sentence: its evidence was checked; what it concludes is up to the authors": "\u6587\uFF1A\u6839\u62E0\u3092\u78BA\u8A8D\u6E08\u307F\u3002\u6587\u306E\u89E3\u91C8\u306F\u8457\u8005\u306B\u3088\u308B\u3082\u306E",
  "Figure or table": "\u56F3\u30FB\u8868",
  "Citation: its link in the text, and its reference entry": "\u5F15\u7528\uFF1A\u672C\u6587\u306E\u30EA\u30F3\u30AF\u3068\u6587\u732E\u4E00\u89A7",
  "Verified": "\u78BA\u8A8D\u6E08\u307F",
  "Suspect": "\u672A\u78BA\u8A8D",
  // The present state (present.js)
  "Changed since the record": "\u8A18\u9332\u306E\u3042\u3068\u306B\u5909\u66F4",
  "Checking\u2026": "\u78BA\u8A8D\u4E2D\u2026",
  "As of the record": "\u8A18\u9332\u306E\u3068\u304A\u308A",
  "Not checked": "\u78BA\u8A8D\u3067\u304D\u3066\u3044\u307E\u305B\u3093",
  "unchanged since the record": "\u8A18\u9332\u3068\u540C\u3058",
  "changed since the record": "\u8A18\u9332\u306E\u3042\u3068\u306B\u5909\u66F4",
  "not confirmed": "\u672A\u78BA\u8A8D",
  "outside the check": "\u5BFE\u8C61\u5916",
  "being checked": "\u78BA\u8A8D\u4E2D",
  "a step: the record names no file for it": "\u51E6\u7406\u306E\u6BB5\u968E\uFF08\u30D5\u30A1\u30A4\u30EB\u306E\u8A18\u9332\u306A\u3057\uFF09",
  "as of the record": "\u8A18\u9332\u306E\u3068\u304A\u308A",
  "When the paper was made: {verdict}": "\u8AD6\u6587\u3092\u4F5C\u3063\u305F\u3068\u304D\uFF1A{verdict}",
  "For the authors: build the paper again with the present version, or add the files, and it can be checked.": "\u8457\u8005\u306E\u65B9\u3078\uFF1A\u3044\u307E\u306E\u7248\u3067\u8AD6\u6587\u3092\u4F5C\u308A\u76F4\u3059\u304B\u3001\u30D5\u30A1\u30A4\u30EB\u3092\u52A0\u3048\u308B\u3068\u3001\u78BA\u8A8D\u3067\u304D\u307E\u3059\u3002",
  "Grey: as of the record, or not checked now": "\u7070\u8272\uFF1A\u8A18\u9332\u306E\u3068\u304A\u308A\u3001\u307E\u305F\u306F\u3044\u307E\u306F\u78BA\u8A8D\u3057\u3066\u3044\u306A\u3044\u3082\u306E",
  "Failed": "\u4E0D\u4E00\u81F4",
  "Exception": "\u5BFE\u8C61\u5916",
  "All": "\u3059\u3079\u3066",
  "Sentences": "\u6587",
  "Values": "\u6570\u5024",
  "Statistics": "\u7D71\u8A08",
  "Tables": "\u8868",
  "Figures": "\u56F3",
  "Citations": "\u5F15\u7528",
  "Other": "\u305D\u306E\u4ED6",
  "Claims by status": "\u72B6\u614B\u3054\u3068\u306E\u6570",
  "Claims by kind": "\u7A2E\u985E\u3054\u3068\u306E\u6570",
  "{n} claims": "{n}\u4EF6",
  "{n} claim": "{n}\u4EF6",
  "{n} citations": "\u5F15\u7528 {n}\u4EF6",
  "{n} citation": "\u5F15\u7528 {n}\u4EF6",
  "No claims match these filters.": "\u6761\u4EF6\u306B\u5408\u3046\u6570\u5024\u306F\u3042\u308A\u307E\u305B\u3093\u3002",
  "No citations match these filters.": "\u6761\u4EF6\u306B\u5408\u3046\u5F15\u7528\u306F\u3042\u308A\u307E\u305B\u3093\u3002",
  "No citations.": "\u5F15\u7528\u306F\u3042\u308A\u307E\u305B\u3093\u3002",
  "{shown} of {total} citations": "\u5F15\u7528 {total}\u4EF6\u4E2D {shown}\u4EF6",
  // Registry statuses (the claim's own status when no provider assessed it)
  "status:verified": "\u78BA\u8A8D\u6E08\u307F",
  "status:frozen": "\u78BA\u8A8D\u6E08\u307F",
  "status:suspect": "\u672A\u78BA\u8A8D",
  "status:registered": "\u767B\u9332\u6E08\u307F",
  "status:unsourced": "\u5143\u8CC7\u6599\u304C\u672A\u767B\u9332",
  "status:stale": "\u53E4\u3044\u78BA\u8A8D",
  "status:mismatch": "\u4E0D\u4E00\u81F4",
  "status:missing": "\u5143\u8CC7\u6599\u304C\u306A\u3044",
  "status:failed": "\u4E0D\u4E00\u81F4",
  "status:exception": "\u5BFE\u8C61\u5916",
  "status:verifying": "\u78BA\u8A8D\u4E2D",
  "status:error": "\u30A8\u30E9\u30FC",
  // The provider's verification verdicts (verification.js)
  "Record match": "\u8A18\u9332\u4E00\u81F4",
  "Source match": "\u5143\u8CC7\u6599\u4E00\u81F4",
  "Re-run match": "\u518D\u8A08\u7B97\u4E00\u81F4",
  "Clean-room match": "\u9694\u96E2\u74B0\u5883\u4E00\u81F4",
  "Link not provable": "\u3064\u306A\u304C\u308A\u3092\u78BA\u8A8D\u3067\u304D\u307E\u305B\u3093",
  "Does not match": "\u98DF\u3044\u9055\u3044\u3042\u308A",
  "The result does not match{reason}": "\u98DF\u3044\u9055\u3044\u3042\u308A{reason}",
  "The link cannot be proven{reason}; the result may still be right": "\u3064\u306A\u304C\u308A\u3092\u78BA\u8A8D\u3067\u304D\u307E\u305B\u3093{reason}\u3002\u7D50\u679C\u304C\u8AA4\u308A\u3068\u306F\u9650\u308A\u307E\u305B\u3093",
  // Source version (source-version.js)
  "History": "\u5C65\u6B74",
  "Commit": "\u30B3\u30DF\u30C3\u30C8",
  "This article was built from the sources at commit {short}": "\u3053\u306E\u8A18\u4E8B\u306F\u30B3\u30DF\u30C3\u30C8 {short} \u306E\u8CC7\u6599\u304B\u3089\u4F5C\u6210",
  "This article was built from the {day} version of the project (commit {short}, {time}).": "\u3053\u306E\u8A18\u4E8B\u306F {day} \u7248\uFF08\u30B3\u30DF\u30C3\u30C8 {short}\u3001{time}\uFF09\u304B\u3089\u4F5C\u6210\u3002",
  "This article was built from the {day} version of the project (commit {short}, {time}) and later changes that are not committed.": "\u3053\u306E\u8A18\u4E8B\u306F {day} \u7248\uFF08\u30B3\u30DF\u30C3\u30C8 {short}\u3001{time}\uFF09\u3068\u3001\u305D\u306E\u5F8C\u306E\u672A\u30B3\u30DF\u30C3\u30C8\u306E\u5909\u66F4\u304B\u3089\u4F5C\u6210\u3002",
  "This article was built from commit {short}.": "\u3053\u306E\u8A18\u4E8B\u306F\u30B3\u30DF\u30C3\u30C8 {short} \u304B\u3089\u4F5C\u6210\u3002",
  "This article was built from commit {short} and later changes that are not committed.": "\u3053\u306E\u8A18\u4E8B\u306F\u30B3\u30DF\u30C3\u30C8 {short} \u3068\u3001\u305D\u306E\u5F8C\u306E\u672A\u30B3\u30DF\u30C3\u30C8\u306E\u5909\u66F4\u304B\u3089\u4F5C\u6210\u3002",
  "No number is connected to data yet.": "\u30C7\u30FC\u30BF\u306B\u3064\u306A\u304C\u3063\u305F\u6570\u5024\u306F\u3001\u307E\u3060\u3042\u308A\u307E\u305B\u3093\u3002",
  // Re-check level (live-triggers.js)
  "Check by": "\u78BA\u8A8D\u306E\u3057\u304B\u305F",
  "Comparing the records": "\u8A18\u9332\u3068\u7167\u5408\u3059\u308B",
  "Comparing with the source": "\u5143\u8CC7\u6599\u3068\u7167\u5408\u3059\u308B",
  "Running it again": "\u8A08\u7B97\u3057\u76F4\u3059",
  "Running it again in a clean environment": "\u9694\u96E2\u74B0\u5883\u3067\u8A08\u7B97\u3057\u76F4\u3059",
  "(coming soon)": "\uFF08\u8FD1\u65E5\u63D0\u4F9B\uFF09",
  // Evidence states (the provider's verdict per claim)
  "Supported": "\u6839\u62E0\u3042\u308A",
  "Not checkable": "\u78BA\u304B\u3081\u3089\u308C\u306A\u3044",
  "No graph": "\u7D4C\u8DEF\u306E\u8A18\u9332\u306A\u3057",
  "Declared by hand": "\u624B\u3067\u7533\u544A",
  // How far a passed check reaches (check-scope.js)
  "Checked up to this value. What the sentence concludes is up to the authors.": "\u78BA\u8A8D\u3057\u305F\u306E\u306F\u3001\u3053\u306E\u6570\u5024\u307E\u3067\u3067\u3059\u3002\u6587\u306E\u89E3\u91C8\u306F\u8457\u8005\u306B\u3088\u308B\u3082\u306E\u3067\u3059\u3002",
  "Checked up to this figure. What the text concludes from it is up to the authors.": "\u78BA\u8A8D\u3057\u305F\u306E\u306F\u3001\u3053\u306E\u56F3\u307E\u3067\u3067\u3059\u3002\u56F3\u306E\u89E3\u91C8\u306F\u8457\u8005\u306B\u3088\u308B\u3082\u306E\u3067\u3059\u3002",
  "The evidence behind this sentence was checked. What it concludes is up to the authors.": "\u78BA\u8A8D\u3057\u305F\u306E\u306F\u3001\u3053\u306E\u6587\u306E\u6839\u62E0\u307E\u3067\u3067\u3059\u3002\u6587\u306E\u89E3\u91C8\u306F\u8457\u8005\u306B\u3088\u308B\u3082\u306E\u3067\u3059\u3002",
  // Banner, traces, re-verify
  "Calculation traces": "\u8A08\u7B97\u306E\u8A18\u9332",
  "{provider} calculation traces": "{provider} \u306E\u8A08\u7B97\u306E\u8A18\u9332",
  "Re-verify": "\u518D\u78BA\u8A8D",
  "Verifying\u2026": "\u78BA\u8A8D\u4E2D\u2026",
  // Coverage check
  "Checking for unregistered claims\u2026": "\u767B\u9332\u3055\u308C\u3066\u3044\u306A\u3044\u6570\u5024\u3092\u63A2\u3057\u3066\u3044\u307E\u3059\u2026",
  "Coverage check": "\u767B\u9332\u3082\u308C\u306E\u78BA\u8A8D",
  "Partial coverage check": "\u767B\u9332\u3082\u308C\u306E\u78BA\u8A8D\uFF08\u4E00\u90E8\uFF09",
  "{scope} \xB7 No unregistered items found (numbers written as words are not checked)": "{scope}\uFF1A\u3082\u308C\u306F\u898B\u3064\u304B\u308A\u307E\u305B\u3093\uFF08\u6587\u5B57\u3067\u66F8\u304B\u308C\u305F\u6570\u306F\u5BFE\u8C61\u5916\uFF09",
  "{scope} \xB7 {n} unregistered items to review (dashed amber marks)": "{scope}\uFF1A\u767B\u9332\u3055\u308C\u3066\u3044\u306A\u3044\u7B87\u6240 {n}\u4EF6\uFF08\u958B\u304F\u3068\u70B9\u7DDA\u306E\u67A0\u3067\u8868\u793A\uFF09",
  "{scope} \xB7 {n} unregistered item to review (dashed amber marks)": "{scope}\uFF1A\u767B\u9332\u3055\u308C\u3066\u3044\u306A\u3044\u7B87\u6240 {n}\u4EF6\uFF08\u958B\u304F\u3068\u70B9\u7DDA\u306E\u67A0\u3067\u8868\u793A\uFF09",
  "Coverage check unavailable": "\u767B\u9332\u3082\u308C\u306E\u78BA\u8A8D\u306F\u3067\u304D\u307E\u305B\u3093\u3067\u3057\u305F",
  "Number": "\u6570\u5024",
  "Figure": "\u56F3",
  "Table": "\u8868",
  "Citation": "\u5F15\u7528",
  "Item": "\u9805\u76EE",
  "Main": "\u672C\u6587",
  "Supplementary": "\u88DC\u8DB3\u8CC7\u6599",
  "p. ": "p. ",
  "No claims yet. Register a claim to link a number to its data and code.": "\u307E\u3060\u6570\u5024\u304C\u767B\u9332\u3055\u308C\u3066\u3044\u307E\u305B\u3093\u3002\u6570\u5024\u3092\u767B\u9332\u3059\u308B\u3068\u3001\u305D\u306E\u5143\u30C7\u30FC\u30BF\u3068\u30B3\u30FC\u30C9\u306B\u3064\u306A\u304C\u308A\u307E\u3059\u3002",
  "The author can do this in SciTeX Writer: select the whole number, right-click it, choose \u201CLink to source\u201D and the file it comes from. Then choose \u201CManuscript\u201D beside \u201CCompile\u201D, and compile.": "\u8457\u8005\u306F SciTeX Writer \u3067\u767B\u9332\u3067\u304D\u307E\u3059\u3002\u6570\u5024\u5168\u4F53\u3092\u9078\u3093\u3067\u53F3\u30AF\u30EA\u30C3\u30AF\u3057\u3001\u300CLink to source\u300D\u3067\u5143\u306E\u30D5\u30A1\u30A4\u30EB\u3092\u9078\u3073\u307E\u3059\u3002\u6B21\u306B\u300CCompile\u300D\u306E\u96A3\u3067\u300CManuscript\u300D\u3092\u9078\u3073\u3001\u30B3\u30F3\u30D1\u30A4\u30EB\u3057\u307E\u3059\u3002",
  // Claims registered once, but gone from the text (claims-in-text.js)
  "No claim is registered in this version of the text.": "\u3053\u306E\u7248\u306E\u672C\u6587\u306B\u306F\u3001\u767B\u9332\u3055\u308C\u305F\u6570\u5024\u304C\u3042\u308A\u307E\u305B\u3093\u3002",
  "{n} registered claim is not in this version of the text (not counted)": "\u767B\u9332\u6E08\u307F\u306E {n}\u4EF6\u306F\u3001\u3053\u306E\u7248\u306E\u672C\u6587\u306B\u3042\u308A\u307E\u305B\u3093\uFF08\u4EF6\u6570\u306B\u542B\u3081\u3066\u3044\u307E\u305B\u3093\uFF09",
  "{n} registered claims are not in this version of the text (not counted)": "\u767B\u9332\u6E08\u307F\u306E {n}\u4EF6\u306F\u3001\u3053\u306E\u7248\u306E\u672C\u6587\u306B\u3042\u308A\u307E\u305B\u3093\uFF08\u4EF6\u6570\u306B\u542B\u3081\u3066\u3044\u307E\u305B\u3093\uFF09",
  "It could not be checked whether {n} claim stands in this version of the text.": "{n}\u4EF6\u306F\u3001\u3053\u306E\u7248\u306E\u672C\u6587\u306B\u3042\u308B\u304B\u3069\u3046\u304B\u3092\u78BA\u304B\u3081\u3089\u308C\u307E\u305B\u3093\u3067\u3057\u305F\u3002",
  "It could not be checked whether {n} claims stand in this version of the text.": "{n}\u4EF6\u306F\u3001\u3053\u306E\u7248\u306E\u672C\u6587\u306B\u3042\u308B\u304B\u3069\u3046\u304B\u3092\u78BA\u304B\u3081\u3089\u308C\u307E\u305B\u3093\u3067\u3057\u305F\u3002",
  "Registered, but not in this version of the text": "\u767B\u9332\u6E08\u307F\u3067\u3059\u304C\u3001\u3053\u306E\u7248\u306E\u672C\u6587\u306B\u306F\u3042\u308A\u307E\u305B\u3093",
  "{shown} of {total} claims": "{total}\u4EF6\u4E2D {shown}\u4EF6",
  // Toolbar, downloads
  "Loading manuscript\u2026": "\u8A18\u4E8B\u3092\u8AAD\u307F\u8FBC\u3093\u3067\u3044\u307E\u3059\u2026",
  "Download PDF": "PDF \u3092\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9",
  "Download the paper (PDF)": "\u8A18\u4E8B\u3092 PDF \u3067\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9",
  "HTML view (offline, one file)": "HTML \u7248\uFF08\u30AA\u30D5\u30E9\u30A4\u30F3\u3067\u958B\u3051\u308B 1 \u30D5\u30A1\u30A4\u30EB\uFF09",
  "This reader with the PDF (and its supplement), as one HTML file that opens offline": "\u3053\u306E\u753B\u9762\u3068 PDF\uFF08\u88DC\u8DB3\u8CC7\u6599\u3092\u542B\u3080\uFF09\u3092\u3001\u30AA\u30D5\u30E9\u30A4\u30F3\u3067\u958B\u3051\u308B 1 \u3064\u306E HTML \u30D5\u30A1\u30A4\u30EB\u306B\u3057\u305F\u3082\u306E",
  "HTML with claims (offline, one file)": "\u6570\u5024\u3064\u304D HTML\uFF08\u30AA\u30D5\u30E9\u30A4\u30F3\u3067\u958B\u3051\u308B 1 \u30D5\u30A1\u30A4\u30EB\uFF09",
  "Evidence bundle (.zip)": "\u6839\u62E0\u4E00\u5F0F\uFF08.zip\uFF09",
  "PDF with highlights": "\u8272\u4ED8\u304D\u306E PDF",
  "PDF with highlights and selected graph": "\u8272\u4ED8\u304D\u306E PDF\uFF08\u9078\u3093\u3060\u7D4C\u8DEF\u56F3\u3064\u304D\uFF09",
  // The selected claim's pane
  "Author interpretation": "\u8457\u8005\u306E\u89E3\u91C8",
  "Claim provenance": "\u6570\u5024\u306E\u51FA\u3069\u3053\u308D",
  "Loading figure\u2026": "\u56F3\u3092\u8AAD\u307F\u8FBC\u3093\u3067\u3044\u307E\u3059\u2026",
  "Go to bibliography entry": "\u6587\u732E\u4E00\u89A7\u3078\u79FB\u52D5",
  "Open source": "\u5143\u8CC7\u6599\u3092\u958B\u304F",
  // What the server says when something cannot be shown (request-errors.js).
  "No evidence graph for this claim.": "\u3053\u306E\u6570\u5024\u306B\u306F\u6839\u62E0\u306E\u7D4C\u8DEF\u304C\u3042\u308A\u307E\u305B\u3093\u3002",
  "This evidence node has no project file available for preview.": "\u3053\u306E\u9805\u76EE\u306B\u306F\u3001\u8868\u793A\u3067\u304D\u308B\u30D5\u30A1\u30A4\u30EB\u304C\u3042\u308A\u307E\u305B\u3093\u3002",
  "This evidence file is outside the project.": "\u3053\u306E\u30D5\u30A1\u30A4\u30EB\u306F\u3001\u30D7\u30ED\u30B8\u30A7\u30AF\u30C8\u306E\u5916\u306B\u3042\u308A\u307E\u3059\u3002",
  "The run has no recorded script available for preview.": "\u3053\u306E\u51E6\u7406\u306B\u306F\u3001\u8868\u793A\u3067\u304D\u308B\u30D7\u30ED\u30B0\u30E9\u30E0\u306E\u8A18\u9332\u304C\u3042\u308A\u307E\u305B\u3093\u3002",
  "The current file differs from the recorded evidence.": "\u4ECA\u306E\u30D5\u30A1\u30A4\u30EB\u306F\u3001\u8A18\u9332\u3057\u305F\u6642\u306E\u3082\u306E\u3068\u9055\u3044\u307E\u3059\u3002",
  "A comparable file hash was not recorded.": "\u6BD4\u3079\u308B\u305F\u3081\u306E\u6307\u7D0B\u304C\u8A18\u9332\u3055\u308C\u3066\u3044\u307E\u305B\u3093\u3002",
  "Evidence node not found.": "\u3053\u306E\u9805\u76EE\u306F\u898B\u3064\u304B\u308A\u307E\u305B\u3093\u3067\u3057\u305F\u3002",
  "Registered claim not found.": "\u3053\u306E\u6570\u5024\u306F\u767B\u9332\u3055\u308C\u3066\u3044\u307E\u305B\u3093\u3002",
  "Registered claim not found": "\u3053\u306E\u6570\u5024\u306F\u767B\u9332\u3055\u308C\u3066\u3044\u307E\u305B\u3093",
  "Rebuild the HTML for this manuscript PDF.": "\u3053\u306E PDF \u306B\u5408\u3046 HTML \u3092\u4F5C\u308A\u76F4\u3057\u3066\u304F\u3060\u3055\u3044\u3002",
  "Paper resource not found": "\u30D5\u30A1\u30A4\u30EB\u304C\u898B\u3064\u304B\u308A\u307E\u305B\u3093\u3067\u3057\u305F",
  "Paper resource is not accessible": "\u3053\u306E\u30D5\u30A1\u30A4\u30EB\u306F\u958B\u3051\u307E\u305B\u3093",
  "Paper resource storage is unavailable": "\u30D5\u30A1\u30A4\u30EB\u306E\u7F6E\u304D\u5834\u6240\u306B\u3001\u4ECA\u3064\u306A\u304C\u308A\u307E\u305B\u3093",
  "manuscript PDF not found": "\u8AD6\u6587\u306E PDF \u304C\u898B\u3064\u304B\u308A\u307E\u305B\u3093\u3067\u3057\u305F",
  "Open the source page": "\u5143\u306E\u30DA\u30FC\u30B8\u3092\u898B\u308B",
  "Opens a page of the app {app} in a new tab. It is not part of this check.": "\u30A2\u30D7\u30EA {app} \u306E\u30DA\u30FC\u30B8\u3092\u65B0\u3057\u3044\u30BF\u30D6\u3067\u958B\u304D\u307E\u3059\u3002\u3053\u306E\u78BA\u8A8D\u306E\u5BFE\u8C61\u5916\u3067\u3059\u3002",
  "Loading evidence graph\u2026": "\u6839\u62E0\u306E\u7D4C\u8DEF\u56F3\u3092\u8AAD\u307F\u8FBC\u3093\u3067\u3044\u307E\u3059\u2026",
  "Loading evidence\u2026": "\u6839\u62E0\u3092\u8AAD\u307F\u8FBC\u3093\u3067\u3044\u307E\u3059\u2026",
  "Archive contents": "\u30A2\u30FC\u30AB\u30A4\u30D6\u306E\u4E2D\u8EAB",
  "Matches recorded hash \xB7 excerpt": "\u8A18\u9332\u3057\u305F\u6307\u7D0B\u3068\u4E00\u81F4\u30FB\u629C\u7C8B",
  "Matches recorded hash": "\u8A18\u9332\u3057\u305F\u6307\u7D0B\u3068\u4E00\u81F4",
  "Text encoding: {name}": "\u6587\u5B57\u30B3\u30FC\u30C9\uFF1A{name}",
  "Page": "\u30DA\u30FC\u30B8",
  "Enlarge page": "\u30DA\u30FC\u30B8\u3092\u62E1\u5927",
  "Fit page to width": "\u5E45\u306B\u5408\u308F\u305B\u308B",
  "This page is an image. The file is unchanged; compare the number yourself.": "\u3053\u306E\u30DA\u30FC\u30B8\u306F\u753B\u50CF\u3067\u3059\u3002\u30D5\u30A1\u30A4\u30EB\u306F\u8A18\u9332\u6642\u3068\u540C\u3058\u3067\u3059\u3002\u6570\u5024\u306F\u898B\u6BD4\u3079\u3066\u3054\u78BA\u8A8D\u304F\u3060\u3055\u3044\u3002",
  "File preview unavailable.": "\u30D5\u30A1\u30A4\u30EB\u306E\u4E2D\u8EAB\u3092\u8868\u793A\u3067\u304D\u307E\u305B\u3093\u3002",
  "Open current file": "\u4ECA\u306E\u30D5\u30A1\u30A4\u30EB\u3092\u958B\u304F",
  "Open file": "\u30D5\u30A1\u30A4\u30EB\u3092\u958B\u304F",
  "Open containing folder": "\u5165\u3063\u3066\u3044\u308B\u30D5\u30A9\u30EB\u30C0\u3092\u958B\u304F",
  "First archive entries": "\u30A2\u30FC\u30AB\u30A4\u30D6\u306E\u6700\u521D\u306E\u9805\u76EE",
  "Recorded hash": "\u8A18\u9332\u3057\u305F\u6307\u7D0B",
  "Input files": "\u5165\u529B\u30D5\u30A1\u30A4\u30EB",
  "Output files": "\u51FA\u529B\u30D5\u30A1\u30A4\u30EB",
  "Verification details": "\u78BA\u8A8D\u306E\u8A73\u7D30",
  "Stated value": "\u8A18\u4E8B\u306E\u6570\u5024",
  "Source value": "\u5143\u8CC7\u6599\u306E\u6570\u5024",
  "not reported by the evidence provider": "\u63D0\u4F9B\u5143\u304B\u3089\u306E\u5831\u544A\u306A\u3057",
  "In the text": "\u672C\u6587\u306E\u5834\u6240",
  "Provider verdict": "\u63D0\u4F9B\u5143\u306E\u5224\u5B9A",
  "Stated vs source": "\u8A18\u4E8B\u3068\u5143\u8CC7\u6599\u306E\u6BD4\u8F03",
  "Runs and files in the claim graph": "\u7D4C\u8DEF\u306B\u542B\u307E\u308C\u308B\u51E6\u7406\u3068\u30D5\u30A1\u30A4\u30EB",
  // The selected claim's pane
  "Supported by evidence": "\u6839\u62E0\u3042\u308A",
  "Not supported": "\u6839\u62E0\u3068\u4E00\u81F4\u3057\u306A\u3044",
  "Registered, not checkable": "\u767B\u9332\u6E08\u307F\u30FB\u78BA\u8A8D\u3067\u304D\u306A\u3044",
  "No evidence graph": "\u6839\u62E0\u306E\u7D4C\u8DEF\u306A\u3057",
  "Declared by hand, not re-run": "\u624B\u3067\u7533\u544A\u30FB\u518D\u5B9F\u884C\u306A\u3057",
  "Details": "\u8A73\u7D30",
  "Printed in: {places}": "\u63B2\u8F09\u5834\u6240\uFF1A{places}",
  "Not marked in the PDFs": "PDF \u4E0A\u306B\u5370\u306A\u3057",
  "Main text": "\u672C\u6587",
  "{document}, page {n}": "{document} {n}\u30DA\u30FC\u30B8",
  "{document}, pages {n}": "{document} {n}\u30DA\u30FC\u30B8",
  "; ": "\u3001",
  "Source: ": "\u5143\u8CC7\u6599\uFF1A",
  "\u2190 Previous claim": "\u2190 \u524D\u306E\u6570\u5024",
  "Next claim \u2192": "\u6B21\u306E\u6570\u5024 \u2192",
  "Next needing inspection": "\u6B21\u306E\u8981\u78BA\u8A8D",
  "Evidence graph": "\u6839\u62E0\u306E\u7D4C\u8DEF",
  "Bundle graph": "\u5168\u4F53\u306E\u7D4C\u8DEF",
  "Open full evidence graph": "\u7D4C\u8DEF\u3092\u5927\u304D\u304F\u8868\u793A",
  "Claim navigation": "\u6570\u5024\u306E\u79FB\u52D5",
  "Source": "\u5143\u8CC7\u6599",
  "Locator": "\u8CC7\u6599\u306E\u4E2D\u306E\u5834\u6240",
  "none linked": "\u767B\u9332\u306A\u3057",
  "none": "\u306A\u3057",
  "not stated": "\u8A18\u8F09\u306A\u3057",
  "differs from the stated value": "\u8A18\u4E8B\u306E\u6570\u5024\u3068\u9055\u3044\u307E\u3059",
  "Where the evidence broke": "\u6839\u62E0\u304C\u9014\u5207\u308C\u305F\u5834\u6240",
  "Runs": "\u51E6\u7406",
  "Checks": "\u78BA\u8A8D\u3057\u305F\u9805\u76EE",
  "Evidence assessment": "\u6839\u62E0\u306E\u5224\u5B9A",
  "Evidence graph nodes": "\u6839\u62E0\u306E\u7D4C\u8DEF\u306B\u3042\u308B\u51E6\u7406\u3068\u30D5\u30A1\u30A4\u30EB",
  "Not in the claim list": "\u4E00\u89A7\u306B\u306A\u3044\u6570\u5024",
  "Claim {n} of {total} in reading order": "\u672C\u6587\u306E\u9806\u3067 {total}\u4EF6\u4E2D {n}\u4EF6\u76EE",
  "{n} of {total} needing inspection": "\u8981\u78BA\u8A8D {total}\u4EF6\u4E2D {n}\u4EF6\u76EE",
  "{n} need inspection": "\u8981\u78BA\u8A8D {n}\u4EF6",
  // The evidence graph and its chain (evidence-chain.js)
  "Expand all stacks": "\u307E\u3068\u307E\u308A\u3092\u3059\u3079\u3066\u958B\u304F",
  "Collapse all": "\u3059\u3079\u3066\u9589\u3058\u308B",
  "No drawing of this graph is available; its sources are listed below.": "\u7D4C\u8DEF\u306E\u56F3\u306F\u3042\u308A\u307E\u305B\u3093\u3002\u5143\u8CC7\u6599\u3092\u4E0B\u306B\u4E26\u3079\u307E\u3059\u3002",
  "Evidence chain": "\u6839\u62E0\u306E\u3064\u306A\u304C\u308A",
  "claim": "\u6570\u5024\u30FB\u6587",
  "output": "\u51FA\u529B",
  "run": "\u51E6\u7406",
  "input": "\u5165\u529B",
  "inputs": "\u5165\u529B",
  "Claim": "\u6570\u5024",
  "Output": "\u51FA\u529B",
  "Run": "\u51E6\u7406",
  "Input": "\u5165\u529B",
  "verified": "\u78BA\u8A8D\u6E08\u307F",
  "failed": "\u4E0D\u4E00\u81F4",
  "missing": "\u898B\u3064\u304B\u3089\u306A\u3044",
  "not checked": "\u672A\u78BA\u8A8D",
  "Mismatched": "\u4E0D\u4E00\u81F4",
  "Missing": "\u898B\u3064\u304B\u3089\u306A\u3044",
  "Changed": "\u5909\u308F\u3063\u3066\u3044\u307E\u3059",
  "shown above": "\u4E0A\u306B\u8868\u793A",
  "{n} more": "\u307B\u304B {n}\u4EF6",
  // Pages pane
  "Pages & bookmarks": "\u30DA\u30FC\u30B8\u3068\u3057\u304A\u308A",
  "Pages": "\u30DA\u30FC\u30B8",
  "Bookmarks": "\u3057\u304A\u308A",
  // The page list (shared-words.js)
  "Page {n}": "{n} \u30DA\u30FC\u30B8",
  "PDF navigation": "\u30DA\u30FC\u30B8\u3068\u3057\u304A\u308A\u306E\u4E00\u89A7",
  "Evidence graph viewport": "\u6839\u62E0\u306E\u7D4C\u8DEF\u306E\u56F3",
  "Ctrl + / \u2212 / 0 to zoom \xB7 right-click for more": "Ctrl \u3068 +\u30FB\u2212\u30FB0 \u3067\u62E1\u5927\u3068\u7E2E\u5C0F\u3002\u53F3\u30AF\u30EA\u30C3\u30AF\u3067\u307B\u304B\u306E\u64CD\u4F5C",
  "Fit": "\u5168\u4F53\u3092\u8868\u793A",
  "Download SVG": "SVG \u3092\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9",
  "Download PNG": "PNG \u3092\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9",
  "Minimize PDF navigation": "\u30DA\u30FC\u30B8\u4E00\u89A7\u3092\u305F\u305F\u3080",
  "Expand PDF navigation": "\u30DA\u30FC\u30B8\u4E00\u89A7\u3092\u958B\u304F",
  "Loading pages\u2026": "\u30DA\u30FC\u30B8\u3092\u8AAD\u307F\u8FBC\u3093\u3067\u3044\u307E\u3059\u2026",
  "Loading bookmarks\u2026": "\u3057\u304A\u308A\u3092\u8AAD\u307F\u8FBC\u3093\u3067\u3044\u307E\u3059\u2026",
  "This PDF has no bookmarks.": "\u3053\u306E PDF \u306B\u3057\u304A\u308A\u306F\u3042\u308A\u307E\u305B\u3093\u3002",
  "Pages unavailable.": "\u30DA\u30FC\u30B8\u3092\u8868\u793A\u3067\u304D\u307E\u305B\u3093\u3002",
  "Bookmarks unavailable.": "\u3057\u304A\u308A\u3092\u8868\u793A\u3067\u304D\u307E\u305B\u3093\u3002",
  "No PDF available.": "PDF \u304C\u3042\u308A\u307E\u305B\u3093\u3002",
  // The marks on the paper, and what a sentence rests on
  "Trace evidence for {claim} ({state})": "\u6839\u62E0\u3092\u898B\u308B\uFF1A{claim}\uFF08{state}\uFF09",
  "evidence verified": "\u6839\u62E0\u3092\u78BA\u8A8D\u6E08\u307F",
  "suspect": "\u672A\u78BA\u8A8D",
  "exception": "\u5BFE\u8C61\u5916",
  "registered": "\u767B\u9332\u6E08\u307F",
  "unknown": "\u4E0D\u660E",
  "verifying": "\u78BA\u8A8D\u4E2D",
  "error": "\u30A8\u30E9\u30FC",
  "Rests on {n} claims": "\u6839\u62E0\u306E\u6570\u5024 {n}\u4EF6",
  "Rests on {n} claim": "\u6839\u62E0\u306E\u6570\u5024 {n}\u4EF6",
  "fails: {names}": "\u4E0D\u4E00\u81F4\uFF1A{names}",
  "not marked in the paper: {names}": "\u672C\u6587\u306B\u5370\u306E\u306A\u3044\u6839\u62E0\uFF1A{names}",
  "holds": "\u6839\u62E0\u3042\u308A",
  "fails": "\u4E0D\u4E00\u81F4",
  "cannot be checked": "\u78BA\u304B\u3081\u3089\u308C\u306A\u3044",
  "has no evidence": "\u7D4C\u8DEF\u306E\u8A18\u9332\u306A\u3057",
  "declared by hand": "\u624B\u3067\u7533\u544A",
  "Inspect reference {key} ({state})": "\u6587\u732E {key} \u3092\u898B\u308B\uFF08{state}\uFF09",
  "Inspect citation {key} ({state})": "\u5F15\u7528 {key} \u3092\u898B\u308B\uFF08{state}\uFF09",
  "Copy full hash: {hash}": "\u6307\u7D0B\uFF08\u30CF\u30C3\u30B7\u30E5\uFF09\u5168\u4F53\u3092\u30B3\u30D4\u30FC\uFF1A{hash}",
  // The claims pane and the toolbar
  "Claims": "\u6570\u5024",
  "Claims pane": "\u6570\u5024\u306E\u6B04",
  "Claims pane width": "\u6570\u5024\u306E\u6B04\u306E\u5E45",
  "Show claims pane": "\u6570\u5024\u306E\u6B04\u3092\u958B\u304F",
  "Hide claims pane": "\u6570\u5024\u306E\u6B04\u3092\u305F\u305F\u3080",
  "Drag to resize the claims pane (double-click: default width)": "\u5F15\u3044\u3066\u6570\u5024\u306E\u6B04\u306E\u5E45\u3092\u5909\u3048\u308B\uFF08\u30C0\u30D6\u30EB\u30AF\u30EA\u30C3\u30AF\u3067\u5143\u306E\u5E45\uFF09",
  "{name}: {verified} of {total} verified": "{name}\uFF1A{total}\u4EF6\u4E2D {verified}\u4EF6\u3092\u78BA\u8A8D\u6E08\u307F",
  "Provenance marks provided by {tool}": "\u6765\u6B74\u306E\u5370\uFF1A{tool}",
  "Manuscript": "\u8A18\u4E8B",
  "Manuscript information": "\u8A18\u4E8B\u306E\u60C5\u5831",
  "Manuscript format": "\u8A18\u4E8B\u306E\u8868\u793A\u5F62\u5F0F",
  "Manuscript in HTML": "HTML \u3067\u8868\u793A\u3057\u305F\u8A18\u4E8B",
  "Document": "\u6587\u66F8",
  "PDF theme": "PDF \u306E\u914D\u8272",
  "More downloads": "\u307B\u304B\u306E\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9",
  "This reader with the PDF (and its supplement) and every claim, as one HTML file that opens offline": "\u3053\u306E\u753B\u9762\u3092\u3001PDF\uFF08\u88DC\u8DB3\u8CC7\u6599\u3082\uFF09\u3068\u3059\u3079\u3066\u306E\u6570\u5024\u3054\u3068\u3001\u30AA\u30D5\u30E9\u30A4\u30F3\u3067\u958B\u3051\u308B 1 \u3064\u306E HTML \u30D5\u30A1\u30A4\u30EB\u306B",
  "The paper's evidence bundle, for verifiers: the PDFs and their sidecars, claims.json, the evidence report and the figures": "\u78BA\u304B\u3081\u308B\u4EBA\u306E\u305F\u3081\u306E\u6839\u62E0\u4E00\u5F0F\uFF1APDF \u3068\u4ED8\u5C5E\u30D5\u30A1\u30A4\u30EB\u3001claims.json\u3001\u6839\u62E0\u306E\u8A18\u9332\u3001\u56F3",
  "calculating\u2026": "\u8A08\u7B97\u4E2D\u2026",
  "Working out the size": "\u5927\u304D\u3055\u3092\u8A08\u7B97\u3057\u3066\u3044\u307E\u3059",
  "Preparing PDF\u2026": "PDF \u3092\u6E96\u5099\u3057\u3066\u3044\u307E\u3059\u2026",
  "Original PDF could not be downloaded.": "\u5143\u306E PDF \u3092\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9\u3067\u304D\u307E\u305B\u3093\u3067\u3057\u305F\u3002",
  "PDF export failed.": "PDF \u3092\u66F8\u304D\u51FA\u305B\u307E\u305B\u3093\u3067\u3057\u305F\u3002",
  "Share": "\u5171\u6709",
  "Share link": "\u5171\u6709\u30EA\u30F3\u30AF",
  "Claim link copied.": "\u6570\u5024\u3078\u306E\u30EA\u30F3\u30AF\u3092\u30B3\u30D4\u30FC\u3057\u307E\u3057\u305F\u3002",
  "Paper link copied.": "\u8A18\u4E8B\u3078\u306E\u30EA\u30F3\u30AF\u3092\u30B3\u30D4\u30FC\u3057\u307E\u3057\u305F\u3002",
  "Copy the selected link.": "\u9078\u3070\u308C\u305F\u30EA\u30F3\u30AF\u3092\u30B3\u30D4\u30FC\u3057\u3066\u304F\u3060\u3055\u3044\u3002",
  "This claim is unavailable in the current paper.": "\u3053\u306E\u6570\u5024\u306F\u3001\u4ECA\u306E\u8A18\u4E8B\u306B\u306F\u3042\u308A\u307E\u305B\u3093\u3002",
  "AI reviews": "AI\u306B\u3088\u308B\u30EC\u30D3\u30E5\u30FC",
  "Open Repository": "\u30EA\u30DD\u30B8\u30C8\u30EA\u3092\u958B\u304F",
  "Older version; latest is": "\u53E4\u3044\u7248\u3067\u3059\u3002\u6700\u65B0\uFF1A",
  "Full screen": "\u5168\u753B\u9762",
  "Leave full screen": "\u5168\u753B\u9762\u3092\u7D42\u3048\u308B",
  "Search in the PDF": "PDF \u306E\u4E2D\u3092\u691C\u7D22",
  "Previous match": "\u524D\u3078",
  "Next match": "\u6B21\u3078",
  "Close search": "\u691C\u7D22\u3092\u9589\u3058\u308B",
  "No matches": "\u898B\u3064\u304B\u308A\u307E\u305B\u3093",
  // The right-click menu
  "View claim evidence": "\u6570\u5024\u306E\u6839\u62E0\u3092\u898B\u308B",
  "Add note here": "\u3053\u3053\u306B\u30E1\u30E2\u3092\u4ED8\u3051\u308B",
  "Comment on this page": "\u3053\u306E\u30DA\u30FC\u30B8\u306B\u30B3\u30E1\u30F3\u30C8",
  "Exit full screen": "\u5168\u753B\u9762\u3092\u7D42\u3048\u308B",
  "Open in new window": "\u65B0\u3057\u3044\u30A6\u30A3\u30F3\u30C9\u30A6\u3067\u958B\u304F",
  "Zoom in": "\u62E1\u5927",
  "Zoom out": "\u7E2E\u5C0F",
  "Fit page": "\u30DA\u30FC\u30B8\u5168\u4F53",
  "Fit width": "\u5E45\u306B\u5408\u308F\u305B\u308B",
  "Download {name}": "{name}\u3092\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9",
  "PDF page actions": "PDF \u306E\u30DA\u30FC\u30B8\u306E\u64CD\u4F5C",
  "Copy text": "\u6587\u5B57\u3092\u30B3\u30D4\u30FC",
  "Hand tool": "\u3064\u304B\u3093\u3067\u52D5\u304B\u3059",
  "Select text": "\u6587\u5B57\u3092\u9078\u3076",
  "PDF colours: match app": "PDF \u306E\u914D\u8272\uFF1A\u753B\u9762\u306B\u5408\u308F\u305B\u308B",
  "PDF colours: light": "PDF \u306E\u914D\u8272\uFF1A\u660E\u308B\u3044",
  "PDF colours: dark": "PDF \u306E\u914D\u8272\uFF1A\u6697\u3044",
  "Copy link": "\u30EA\u30F3\u30AF\u3092\u30B3\u30D4\u30FC",
  // Comments
  "Loading comments\u2026": "\u30B3\u30E1\u30F3\u30C8\u3092\u8AAD\u307F\u8FBC\u3093\u3067\u3044\u307E\u3059\u2026",
  "No comments yet.": "\u30B3\u30E1\u30F3\u30C8\u306F\u307E\u3060\u3042\u308A\u307E\u305B\u3093\u3002",
  "Comments are unavailable. Reopen the discussion to try again.": "\u30B3\u30E1\u30F3\u30C8\u3092\u8868\u793A\u3067\u304D\u307E\u305B\u3093\u3002\u958B\u304D\u76F4\u3057\u3066\u304F\u3060\u3055\u3044\u3002",
  "Attach to": "\u4ED8\u3051\u308B\u5834\u6240",
  "Comment": "\u30B3\u30E1\u30F3\u30C8",
  "Post comment": "\u30B3\u30E1\u30F3\u30C8\u3092\u9001\u308B",
  "Posting comment\u2026": "\u9001\u3063\u3066\u3044\u307E\u3059\u2026",
  "Comment posted.": "\u30B3\u30E1\u30F3\u30C8\u3092\u9001\u308A\u307E\u3057\u305F\u3002",
  "Could not post your comment. Your draft is still here.": "\u9001\u308C\u307E\u305B\u3093\u3067\u3057\u305F\u3002\u66F8\u3044\u305F\u6587\u306F\u6B8B\u3063\u3066\u3044\u307E\u3059\u3002",
  "PDF page {n}": "PDF {n} \u30DA\u30FC\u30B8",
  "Supplementary page {n}": "\u88DC\u8DB3\u8CC7\u6599 {n} \u30DA\u30FC\u30B8",
  "note location": "\u30E1\u30E2\u306E\u5834\u6240",
  "Quoted passage": "\u5F15\u7528\u3057\u305F\u6587",
  // The selected claim, its figure and its citation
  "Claim detail": "\u6570\u5024\u306E\u8A73\u3057\u3044\u5185\u5BB9",
  "Provider checks": "\u63D0\u4F9B\u5143\u304C\u78BA\u8A8D\u3057\u305F\u9805\u76EE",
  "{file}, line {n}": "{file} {n}\u884C\u76EE",
  "Status: {status}": "\u72B6\u614B\uFF1A{status}",
  "source: ": "\u5143\u8CC7\u6599\uFF1A",
  "script: ": "\u30B9\u30AF\u30EA\u30D7\u30C8\uFF1A",
  "hash: ": "\u6307\u7D0B\uFF08\u30CF\u30C3\u30B7\u30E5\uFF09\uFF1A",
  "session: ": "\u5B9F\u884C\uFF1A",
  "location: ": "\u672C\u6587\u306E\u5834\u6240\uFF1A",
  "figure: ": "\u56F3\uFF1A",
  "external": "\u30D7\u30ED\u30B8\u30A7\u30AF\u30C8\u5916",
  "No evidence graph: {reason}": "\u6839\u62E0\u306E\u7D4C\u8DEF\u306A\u3057\uFF1A{reason}",
  "Drawn by the evidence provider {name}": "{name} \u304C\u63CF\u3044\u305F\u56F3",
  "Processing": "\u51E6\u7406",
  "Open {name} with its provenance": "{name} \u3068\u6765\u6B74\u3092\u958B\u304F",
  "the figure": "\u56F3",
  "Figure unavailable: {reason}": "\u56F3\u3092\u8868\u793A\u3067\u304D\u307E\u305B\u3093\uFF1A{reason}",
  "the figure port did not answer": "\u56F3\u306E\u63D0\u4F9B\u5143\u304B\u3089\u5FDC\u7B54\u304C\u3042\u308A\u307E\u305B\u3093",
  "Close": "\u9589\u3058\u308B",
  "No provenance links.": "\u6765\u6B74\u306E\u30EA\u30F3\u30AF\u306F\u3042\u308A\u307E\u305B\u3093\u3002",
  "Evidence unavailable.": "\u6839\u62E0\u3092\u8868\u793A\u3067\u304D\u307E\u305B\u3093\u3002",
  "Source recipe": "\u56F3\u306E\u5143\u306E\u8A2D\u5B9A",
  "Open recipe in {app}": "{app} \u3067\u56F3\u306E\u8A2D\u5B9A\u3092\u958B\u304F",
  "Source recipe unavailable.": "\u56F3\u306E\u5143\u306E\u8A2D\u5B9A\u306F\u3042\u308A\u307E\u305B\u3093\u3002",
  "Citation evidence": "\u5F15\u7528\u306E\u6839\u62E0",
  "Provider status": "\u63D0\u4F9B\u5143\u306E\u72B6\u614B",
  "No retrieval graph is recorded for this citation.": "\u3053\u306E\u5F15\u7528\u306B\u306F\u3001\u8ABF\u3079\u305F\u7D4C\u8DEF\u306E\u8A18\u9332\u304C\u3042\u308A\u307E\u305B\u3093\u3002",
  "Entry compared with the resolved record": "\u6587\u732E\u4E00\u89A7\u3068\u3001\u8ABF\u3079\u305F\u8A18\u9332\u306E\u6BD4\u8F03",
  "Field": "\u9805\u76EE",
  "In the bibliography": "\u6587\u732E\u4E00\u89A7",
  "In the resolved record": "\u8ABF\u3079\u305F\u8A18\u9332",
  "Title": "\u984C\u540D",
  "First author": "\u7B2C\u4E00\u8457\u8005",
  "Year": "\u5E74",
  "match": "\u4E00\u81F4",
  "differs": "\u9055\u3046",
  "not compared": "\u6BD4\u3079\u3066\u3044\u307E\u305B\u3093",
  "Looked up in {name}": "{name} \u3067\u78BA\u8A8D",
  "checked {when}": "\u78BA\u8A8D\u65E5\u6642 {when}",
  "Entry in {file}": "\u6587\u732E\u4E00\u89A7 {file}",
  "cited in {file}": "\u5F15\u7528\u3057\u305F\u5834\u6240 {file}",
  // Without a paper, bulk re-check, reproduction receipt
  "No paper yet": "\u8A18\u4E8B\u306F\u307E\u3060\u3042\u308A\u307E\u305B\u3093",
  "Open a paper from your project to read it here.": "\u30D7\u30ED\u30B8\u30A7\u30AF\u30C8\u306E\u8A18\u4E8B\u3092\u958B\u304F\u3068\u3001\u3053\u3053\u3067\u8AAD\u3081\u307E\u3059\u3002",
  "Re-verify all": "\u3059\u3079\u3066\u518D\u78BA\u8A8D",
  "self-proof FAILED on {date}: {first}": "\u518D\u73FE\u306E\u78BA\u8A8D\u306B\u5931\u6557\uFF08{date}\uFF09\uFF1A{first}",
  "self-proof: {ok}/{committed} claims re-derived from a fresh checkout on {date}": "\u518D\u73FE\u306E\u78BA\u8A8D\uFF1A\u65B0\u3057\u304F\u53D6\u308A\u51FA\u3057\u305F\u8CC7\u6599\u304B\u3089 {committed}\u4EF6\u4E2D {ok}\u4EF6\u3092\u518D\u8A08\u7B97\uFF08{date}\uFF09"
};
function readerLanguage(node) {
  const doc = typeof document === "undefined" ? null : document;
  const root2 = doc?.getElementById("live-paper-root");
  const lang = (node?.closest?.("[lang]") ?? root2?.closest?.("[lang]"))?.getAttribute("lang") || doc?.documentElement?.lang || doc && globalThis.navigator?.language || "en";
  return String(lang).toLowerCase().startsWith("ja") ? "ja" : "en";
}
function t(text2, vars = {}, node) {
  const source = readerLanguage(node) === "ja" ? JA[text2] ?? text2 : text2;
  return source.replace(/\{(\w+)\}/g, (match, name) => name in vars ? String(vars[name]) : match);
}
function localizeStatic(root2 = document) {
  for (const node of root2.querySelectorAll("[data-lp-t]")) {
    if (readerLanguage(node) !== "ja") continue;
    node.textContent = t(node.dataset.lpT || node.textContent.trim(), {}, node);
  }
  for (const [attribute, key] of [["placeholder", "lpTPlaceholder"], ["aria-label", "lpTLabel"], ["title", "lpTTitle"]]) {
    for (const node of root2.querySelectorAll(`[data-lp-t-${attribute === "aria-label" ? "label" : attribute}]`)) {
      if (readerLanguage(node) !== "ja") continue;
      node.setAttribute(attribute, t(node.dataset[key] || node.getAttribute(attribute) || "", {}, node));
    }
  }
}

// src/scitex_live_paper/_django/static/live_paper/js/share.js
function bindShare(root2) {
  const share = root2.querySelector(".lp-share");
  const page = new URL(location.href);
  const project = root2.dataset.viewProject || page.searchParams.get("project");
  if (page.searchParams.has("working_dir") && !root2.dataset.viewProject) return;
  const button = share.querySelector("button");
  const status = share.querySelector('[role="status"]');
  const input = share.querySelector("input");
  share.hidden = false;
  button.addEventListener("click", async () => {
    const link2 = new URL(page.pathname, page.origin);
    if (project) link2.searchParams.set("project", project);
    link2.searchParams.set("shared", "1");
    const panel = root2.querySelector("#lp-selection-panel:not([hidden])");
    const claim = panel?.closest("#live-paper-claims").dataset.pinnedClaim;
    if (claim) link2.searchParams.set("claim", claim);
    input.hidden = true;
    try {
      await navigator.clipboard.writeText(link2.href);
      status.textContent = t(claim ? "Claim link copied." : "Paper link copied.");
    } catch {
      input.value = link2.href;
      input.hidden = false;
      input.focus();
      input.select();
      status.textContent = t("Copy the selected link.");
    }
  });
  return status;
}
function openSharedClaim(root2, claims, status, goTo) {
  const params = new URL(location.href).searchParams;
  const claim = params.get("claim");
  if (params.get("shared") !== "1" || !claim) return;
  if (!claims.some((entry) => entry.claim_id === claim)) {
    if (status) status.textContent = t("This claim is unavailable in the current paper.");
    return;
  }
  const anchor = root2.querySelector('[data-overlay-id="' + CSS.escape(claim) + '"]');
  if (anchor) {
    anchor.scrollIntoView({ block: "center", inline: "nearest", behavior: "instant" });
    anchor.click();
  } else {
    goTo?.(claim);
    root2.dispatchEvent(new CustomEvent("live-paper:claim", { bubbles: true, detail: { id: claim } }));
  }
  const toggle = root2.querySelector(".lp-reader-evidence-toggle");
  if (getComputedStyle(toggle).display !== "none" && toggle.getAttribute("aria-expanded") === "false") {
    toggle.click();
  }
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-provider.js
function createRichPdfViewer(options) {
  const { container, createPdfViewer, ports = {}, rendererOptions = {} } = options;
  if (typeof createPdfViewer !== "function") throw new TypeError("SDK PDF factory required");
  if (typeof ports.documents?.resolve !== "function") throw new TypeError("Document port required");
  let current = null;
  let overlays = [];
  let comments = [];
  let sequence = 0;
  let disposed = false;
  const pages = /* @__PURE__ */ new Map();
  const layers = /* @__PURE__ */ new Map();
  let popup = null;
  let selectedOverlayId = null;
  const feed = createFeed(options.feedContainer, chooseFeedEntry, ports.feed?.renderEntry);
  const emit = (event) => ports.events?.emit?.({ documentId: current?.id ?? null, ...event });
  const allow = (action, target) => {
    const canonical = target?.overlayId ? overlays.find((item) => item.id === target.overlayId) : null;
    return Boolean(current && !current.readonly && !disposed && !target?.readonly && !canonical?.readonly && ports.policy?.canMutate?.({ document: current, action, target }) !== false);
  };
  const preview = ports.preview && createOverlayPreview(container, ports.preview);
  const hooks = rendererOptions.hooks ?? {};
  const renderer = createPdfViewer({
    ...rendererOptions,
    container,
    hooks: {
      ...hooks,
      onPageRender(page, viewport, surface) {
        if (!surface?.element || typeof surface.pdfToViewportRect !== "function") throw new Error("SDK PDF page surface unavailable; update to a provider-capable SDK build");
        pages.set(page, surface);
        paint(page);
        hooks.onPageRender?.(page, viewport, surface);
      },
      onPenInput(input) {
        if (!allow("mark-create", input)) {
          emit({ type: "mutation-refused", action: "mark-create" });
          return;
        }
        if (ports.mutations?.createMark) {
          const document2 = current;
          Promise.resolve().then(() => ports.mutations.createMark(document2, input)).catch((error) => emit({ type: "mutation-error", action: "mark-create", documentId: document2.id, error }));
        } else hooks.onPenInput?.(input);
        emit({ type: "pen-input", input });
      },
      onRegionSelect(region) {
        if (!allow("region-select", region)) return;
        hooks.onRegionSelect?.(region);
        emit({ type: "region-select", region });
      }
    }
  });
  function setOverlays(values2) {
    overlays = Array.isArray(values2) ? [...values2] : [];
    repaint();
  }
  function setComments(values2) {
    comments = Array.isArray(values2) ? [...values2] : [];
    repaint();
  }
  function repaint() {
    for (const page of pages.keys()) paint(page);
  }
  function rectStyle(element2, surface, bbox) {
    const [x0, y0, x1, y1] = surface.pdfToViewportRect(bbox);
    Object.assign(element2.style, { position: "absolute", left: `${Math.min(x0, x1)}px`, top: `${Math.min(y0, y1)}px`, width: `${Math.abs(x1 - x0)}px`, height: `${Math.abs(y1 - y0)}px`, pointerEvents: "auto" });
  }
  function paint(page) {
    const surface = pages.get(page);
    if (!surface?.element.isConnected || disposed) return;
    const previousLayer = layers.get(page);
    const layer = document.createElement("div");
    layer.className = "lp-rich-overlays";
    Object.assign(layer.style, { position: "absolute", inset: "0", pointerEvents: "none", zIndex: "4" });
    surface.element.append(layer);
    layers.set(page, layer);
    for (const overlay of overlays.filter((item) => item.page === page && validBox(item.bbox))) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "lp-rich-overlay";
      button.dataset.overlayId = overlay.id;
      button.dataset.status = overlay.status ?? "";
      if (overlay.appearance) button.dataset.appearance = overlay.appearance;
      if (overlay.id === selectedOverlayId) button.setAttribute("aria-current", "true");
      button.setAttribute("aria-label", overlay.label || `Overlay ${overlay.id}`);
      if (preview) {
        button.setAttribute("aria-haspopup", "dialog");
        button.setAttribute("aria-expanded", "false");
      } else button.title = overlay.label || overlay.id;
      rectStyle(button, surface, overlay.bbox);
      const count = comments.filter((comment) => comment.target?.overlayId === overlay.id).length;
      if (count) {
        const badge = document.createElement("span");
        badge.className = "lp-rich-comment-count";
        badge.textContent = `\u270E${count}`;
        button.append(badge);
      }
      const target = { overlayId: overlay.id, page, bbox: overlay.bbox, readonly: overlay.readonly };
      button.addEventListener("click", () => {
        if (preview) {
          selectOverlay(overlay.id);
          feed?.selectOverlay(overlay.id);
          preview.show(button, overlay, true);
          emit({ type: "overlay-select", target, overlay });
        } else selectTarget(target, button, overlay);
      });
      for (const type of ["pointerenter", "focus"]) {
        button.addEventListener(type, (event) => {
          if (event.pointerType === "touch") return;
          preview?.show(button, overlay);
          emit({ type: "overlay-preview", overlay });
        });
      }
      for (const type of ["pointerleave", "blur"]) {
        button.addEventListener(type, () => preview?.leave(button));
      }
      layer.append(button);
    }
    for (const comment of comments.filter((item) => !item.target?.overlayId && item.target?.page === page && validBox(item.target.bbox))) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "lp-rich-comment-marker";
      button.textContent = "\u270E";
      button.setAttribute("aria-label", `Comment: ${comment.body || ""}`);
      rectStyle(button, surface, comment.target.bbox);
      button.style.width = "24px";
      button.style.height = "24px";
      button.addEventListener("click", () => selectTarget(comment.target, button));
      layer.append(button);
    }
    preview?.reanchor(previousLayer, layer);
    previousLayer?.remove();
  }
  function selectOverlay(overlayId) {
    selectedOverlayId = overlayId ?? null;
    for (const layer of layers.values()) {
      for (const element2 of layer.querySelectorAll("[data-overlay-id]")) {
        if (element2.dataset.overlayId === selectedOverlayId) {
          element2.setAttribute("aria-current", "true");
        } else {
          element2.removeAttribute("aria-current");
        }
      }
    }
  }
  function chooseFeedEntry(entry) {
    preview?.close();
    const overlay = overlays.find((item) => item.id === entry.overlayId);
    selectOverlay(overlay?.id);
    if (overlay && ports.feed?.navigate) {
      ports.feed.navigate(overlay);
    } else {
      const anchor = [...layers.get(overlay?.page)?.children ?? []].find((element2) => element2.dataset.overlayId === entry.overlayId);
      anchor?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
    emit({ type: "feed-select", entry, overlay: overlay ?? null });
  }
  function selectTarget(target, anchor, overlay = null) {
    if (disposed || !current) return;
    popup?.remove();
    selectOverlay(target.overlayId);
    feed?.selectOverlay(target.overlayId);
    emit({ type: "overlay-select", target, overlay });
    const panel = document.createElement("section");
    panel.className = "lp-rich-comments";
    if (!options.commentsContainer) Object.assign(panel.style, { position: "fixed", right: "24px", bottom: "24px", zIndex: "100" });
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "PDF comments");
    const close = document.createElement("button");
    close.type = "button";
    close.textContent = "Close comments";
    close.addEventListener("click", () => {
      panel.remove();
      anchor?.focus();
    });
    panel.append(close);
    const targetComments = comments.filter((item) => sameTarget(item.target, target));
    const title = target.overlayId ? "Overlay comments" : `Page ${target.page} comments`;
    void renderPdfDiscussion(panel, {
      title,
      load: () => targetComments,
      post: ports.comments?.create && allow("comment-create", target) ? (body) => createComment(target, body) : void 0
    });
    (options.commentsContainer || container).append(panel);
    popup = panel;
    emit({ type: "comments-open", target });
  }
  async function createComment(target, body) {
    if (!allow("comment-create", target)) throw new Error("Comment mutation refused by document policy");
    if (!ports.comments?.create) throw new Error("Comment mutation port unavailable");
    if (!body?.trim()) throw new Error("Comment text required");
    const document2 = current;
    const token = sequence;
    try {
      const comment = await ports.comments.create(document2, target, body.trim());
      if (!comment?.id) throw new Error("Comment port returned no saved comment identity");
      if (disposed || token !== sequence) return comment;
      comments = [...comments.filter((item) => item.id !== comment.id), comment];
      repaint();
      emit({ type: "comment-created", comment });
      return comment;
    } catch (error) {
      emit({ type: "mutation-error", action: "comment-create", documentId: document2.id, error });
      throw error;
    }
  }
  async function refresh() {
    if (!current || disposed) return;
    const token = sequence;
    const document2 = current;
    const requests = [
      Promise.resolve().then(() => ports.overlays?.list?.(document2) ?? overlays),
      Promise.resolve().then(() => ports.comments?.list?.(document2) ?? comments),
      Promise.resolve().then(() => feed && ports.feed?.list?.(document2))
    ];
    const values2 = await Promise.allSettled(requests);
    if (disposed || token !== sequence) return;
    if (values2[0].status === "fulfilled") overlays = [...values2[0].value || []];
    else emit({ type: "port-error", port: "overlays", error: values2[0].reason });
    if (values2[1].status === "fulfilled") comments = [...values2[1].value || []];
    else emit({ type: "port-error", port: "comments", error: values2[1].reason });
    if (values2[2].status === "rejected") {
      emit({ type: "port-error", port: "feed", error: values2[2].reason });
    } else if (values2[2].value != null) {
      feed?.setEntries(values2[2].value);
    }
    repaint();
  }
  async function load(key) {
    if (disposed) throw new Error("PDF provider has been destroyed");
    const token = ++sequence;
    preview?.close();
    popup?.remove();
    popup = null;
    current = null;
    selectedOverlayId = null;
    feed?.reset();
    for (const layer of layers.values()) layer.remove();
    layers.clear();
    pages.clear();
    const document2 = await ports.documents.resolve(key);
    if (!document2?.id || !document2.src) throw new Error("Document port must return id and src");
    if (disposed || token !== sequence) return false;
    current = document2;
    pages.clear();
    overlays = [];
    comments = [];
    await refresh();
    if (disposed || token !== sequence) return false;
    await renderer.load(document2.src);
    if (disposed || token !== sequence) return false;
    emit({ type: "document-loaded" });
    return true;
  }
  function destroy() {
    if (disposed) return;
    disposed = true;
    sequence++;
    popup?.remove();
    preview?.close();
    feed?.destroy();
    for (const layer of layers.values()) layer.remove();
    layers.clear();
    pages.clear();
    renderer.destroy();
  }
  return {
    renderer,
    load,
    refresh,
    setOverlays,
    setComments,
    setFeedFilter: (filter) => feed?.setFilter(filter),
    selectOverlay,
    selectTarget,
    createComment,
    destroy
  };
}
async function renderPdfDiscussion(container, { title = "Comments", load, post, targetControl, labelTarget }) {
  const doc = container.ownerDocument;
  function element2(tag, text2, className) {
    const node = doc.createElement(tag);
    if (text2) node.textContent = text2;
    if (className) node.className = className;
    return node;
  }
  const section = element2("section", "", "rpdf-discussion");
  section.setAttribute("aria-label", title);
  const heading = element2("h3", title);
  const status = element2("p", "Loading comments\u2026");
  status.setAttribute("role", "status");
  const list = element2("ul", "", "rpdf-discussion-list");
  section.append(heading, status, list);
  container.append(section);
  function show2(comment) {
    const item = element2("li");
    const info = [labelTarget?.(comment.target), comment.author || "Anonymous"].filter(Boolean);
    const byline = element2("p", info.join(" \xB7 "), "rpdf-discussion-byline");
    if (comment.createdAt) {
      const time = element2("time", " \xB7 " + comment.createdAt.replace("T", " ").slice(0, 16) + " UTC");
      time.dateTime = comment.createdAt;
      byline.append(time);
    }
    item.append(byline, element2("p", comment.body, "rpdf-discussion-text"));
    list.append(item);
  }
  try {
    for (const comment of await load()) show2(comment);
    status.textContent = list.childElementCount ? "" : "No comments yet.";
  } catch {
    status.textContent = "Comments are unavailable. Reopen the discussion to try again.";
    return;
  }
  if (!post) return;
  const form = element2("form");
  if (targetControl) form.append(targetControl);
  const label = element2("label", "Comment");
  const input = element2("textarea", "", "stx-textarea");
  input.required = true;
  input.rows = 3;
  label.append(input);
  const submit = element2("button", "Post comment", "stx-button stx-button--primary");
  submit.type = "submit";
  const feedback = element2("p");
  feedback.setAttribute("role", "status");
  form.append(label, submit, feedback);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text2 = input.value.trim();
    if (!text2 || submit.disabled) return;
    submit.disabled = true;
    input.readOnly = true;
    feedback.textContent = "Posting comment\u2026";
    try {
      show2(await post(text2));
      status.textContent = "";
      input.value = "";
      feedback.textContent = "Comment posted.";
    } catch {
      feedback.textContent = "Could not post your comment. Your draft is still here.";
    } finally {
      input.readOnly = false;
      submit.disabled = false;
    }
  });
  section.append(form);
}
function createOverlayPreview(container, port) {
  let active = null;
  let timer;
  let restoringFocus = false;
  function close(restore = false) {
    clearTimeout(timer);
    if (!active) return;
    const { anchor, panel, listeners } = active;
    active = null;
    listeners.abort();
    anchor.setAttribute("aria-expanded", "false");
    panel.remove();
    if (restore && anchor.isConnected) {
      restoringFocus = true;
      anchor.focus({ preventScroll: true });
      restoringFocus = false;
    }
  }
  function leave(anchor) {
    clearTimeout(timer);
    if (!active || active.anchor !== anchor || active.pinned) return;
    timer = setTimeout(() => close(), 180);
  }
  function show2(anchor, overlay, pin = false) {
    if (restoringFocus) return;
    clearTimeout(timer);
    if (active?.anchor === anchor) {
      if (pin) {
        active.pinned = true;
        active.panel.focus({ preventScroll: true });
      }
      return;
    }
    if (active?.pinned && !pin) return;
    close();
    const panel = document.createElement("section");
    panel.className = port.compact ? "lp-rich-preview lp-compact-preview" : "lp-rich-preview";
    panel.setAttribute("popover", "manual");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", overlay.label || "PDF evidence");
    panel.tabIndex = -1;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "lp-rich-preview-close";
    button.setAttribute("aria-label", "Close evidence preview");
    button.textContent = "\xD7";
    button.addEventListener("click", () => close(true));
    const content = document.createElement("div");
    panel.append(button, content);
    container.append(panel);
    panel.showPopover?.();
    const listeners = new AbortController();
    const { signal } = listeners;
    active = { anchor, panel, listeners, pinned: pin, place };
    anchor.setAttribute("aria-expanded", "true");
    function place() {
      const rect = active?.anchor.getBoundingClientRect();
      if (!rect) return;
      if (!active.anchor.isConnected || !rect.width || !rect.height) {
        close();
        return;
      }
      const margin = 8;
      const horizontal = rect.right + panel.offsetWidth + margin <= innerWidth ? rect.right + margin : rect.left - panel.offsetWidth - margin;
      const hasSideRoom = horizontal >= margin && rect.width < innerWidth / 2;
      const left = hasSideRoom ? horizontal : rect.left;
      const top = hasSideRoom ? rect.top : rect.bottom + margin;
      panel.style.left = Math.max(margin, Math.min(left, innerWidth - panel.offsetWidth - margin)) + "px";
      panel.style.top = Math.max(margin, Math.min(top, innerHeight - panel.offsetHeight - margin)) + "px";
    }
    const resize = new ResizeObserver(place);
    resize.observe(panel);
    signal.addEventListener("abort", () => resize.disconnect(), { once: true });
    panel.addEventListener("pointerenter", () => clearTimeout(timer));
    panel.addEventListener("pointerleave", (event) => {
      if (!active?.anchor.contains(event.relatedTarget)) leave(active?.anchor);
    });
    panel.addEventListener("focusin", () => clearTimeout(timer));
    panel.addEventListener("focusout", (event) => {
      if (!panel.contains(event.relatedTarget) && event.relatedTarget !== active?.anchor) leave(active?.anchor);
    });
    document.addEventListener("scroll", place, { capture: true, signal });
    window.addEventListener("resize", place, { signal });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        close(active.pinned || panel.contains(document.activeElement));
      }
    }, { signal });
    document.addEventListener("pointerdown", (event) => {
      if (!active?.anchor.contains(event.target) && !panel.contains(event.target)) close();
    }, { signal });
    port.render(content, overlay, signal);
    place();
    if (pin) panel.focus({ preventScroll: true });
  }
  function reanchor(previousLayer, newLayer) {
    if (!active || !previousLayer?.contains(active.anchor)) return;
    const { anchor } = active;
    const replacement = [...newLayer.children].find(
      (element2) => element2.dataset.overlayId === anchor.dataset.overlayId
    );
    if (!replacement) {
      close();
      return;
    }
    active.anchor = replacement;
    replacement.setAttribute("aria-expanded", "true");
    if (document.activeElement === anchor) replacement.focus({ preventScroll: true });
    active.place();
  }
  return { show: show2, leave, close, reanchor };
}
function validBox(box) {
  return Array.isArray(box) && box.length === 4 && box.every(Number.isFinite);
}
function sameTarget(left, right) {
  if (left?.overlayId || right?.overlayId) return Boolean(left?.overlayId && left.overlayId === right?.overlayId);
  return left?.page === right?.page && JSON.stringify(left?.bbox) === JSON.stringify(right?.bbox);
}
function createFeed(container, choose, renderEntry) {
  if (!container) return null;
  const list = container.ownerDocument.createElement("ul");
  list.className = "scitex-rich-pdf-feed";
  container.append(list);
  let rows = [];
  let selected = null;
  let filter = null;
  function updateVisibility() {
    for (const row of rows) row.element.hidden = filter ? !filter(row.entry) : false;
  }
  function select(row, scroll = false) {
    selected?.button.removeAttribute("aria-current");
    selected = row ?? null;
    selected?.button.setAttribute("aria-current", "true");
    if (scroll && selected && !selected.element.hidden) selected.element.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  function setEntries(entries) {
    const selectedId = selected?.entry.id;
    select(null);
    rows = entries.map((entry) => {
      const element2 = list.ownerDocument.createElement("li");
      const button = list.ownerDocument.createElement("button");
      button.type = "button";
      button.textContent = entry.label;
      const row = { entry, element: element2, button };
      button.addEventListener("click", () => {
        select(row);
        choose(entry);
      });
      element2.append(button);
      const content = renderEntry?.(entry);
      if (content) element2.append(content);
      return row;
    });
    updateVisibility();
    list.replaceChildren(...rows.map((row) => row.element));
    select(rows.find((row) => row.entry.id === selectedId));
  }
  return {
    setEntries,
    setFilter(nextFilter) {
      filter = nextFilter;
      updateVisibility();
    },
    selectOverlay(overlayId) {
      if (overlayId != null) select(rows.find((row) => row.entry.overlayId === overlayId), true);
    },
    reset() {
      setEntries([]);
    },
    destroy() {
      list.remove();
    }
  };
}
function createPdfNavigation({
  container,
  toggle: externalToggle,
  pdfjs,
  onDocument,
  initiallyOpen = !externalToggle
}) {
  const controls = document.createElement("div");
  controls.className = "rpdf-nav-controls";
  const content = document.createElement("div");
  content.className = "rpdf-nav-content";
  container.classList.add("rpdf-navigation");
  container.hidden = false;
  const titlebar = document.createElement("div");
  titlebar.className = "rpdf-nav-titlebar";
  const title = document.createElement("span");
  title.textContent = "Pages & bookmarks";
  const toggle = control("", () => setOpen(container.hasAttribute("data-collapsed")));
  toggle.className = "rpdf-nav-toggle";
  content.id = container.id + "-content";
  toggle.setAttribute("aria-controls", content.id);
  titlebar.append(title, toggle);
  if (externalToggle) container.replaceChildren(controls, content);
  else container.replaceChildren(titlebar, controls, content);
  const pagePanel = document.createElement("div");
  const bookmarkPanel = document.createElement("div");
  content.append(pagePanel, bookmarkPanel);
  const pageTab = control("Pages", () => select("pages"));
  const bookmarkTab = control("Bookmarks", () => select("bookmarks"));
  controls.append(pageTab, bookmarkTab);
  let generation = 0;
  let observer;
  let ready = false;
  let destination;
  const surfaces = /* @__PURE__ */ new Map();
  const events = new AbortController();
  function control(label, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", action);
    return button;
  }
  function select(view) {
    const pages = view === "pages";
    pagePanel.hidden = !pages;
    bookmarkPanel.hidden = pages;
    pageTab.setAttribute("aria-pressed", String(pages));
    bookmarkTab.setAttribute("aria-pressed", String(!pages));
    content.scrollTop = 0;
  }
  function setOpen(open) {
    if (externalToggle) {
      container.hidden = !open;
      externalToggle.setAttribute("aria-expanded", String(open));
      return;
    }
    container.toggleAttribute("data-collapsed", !open);
    title.hidden = controls.hidden = content.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? "\u2039" : "\u203A";
    toggle.title = open ? "Minimize PDF navigation" : "Expand PDF navigation";
    toggle.setAttribute("aria-label", toggle.title);
  }
  externalToggle?.addEventListener("click", () => setOpen(container.hidden), { signal: events.signal });
  container.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || container.hasAttribute("data-collapsed")) return;
    setOpen(false);
    (externalToggle || toggle).focus();
    event.stopPropagation();
  }, { signal: events.signal });
  select("pages");
  setOpen(initiallyOpen);
  function choose(target) {
    destination = target;
    jump();
  }
  function jump() {
    if (!destination) return;
    const surface = surfaces.get(destination.page);
    if (!surface?.element.isConnected) return;
    const scrollRoot = surface.element.ownerDocument.scrollingElement;
    const scroller = closestScrollContainer(surface.element) || scrollRoot;
    if (destination.bbox && scroller) {
      const [, y0, , y1] = surface.pdfToViewportRect(destination.bbox);
      const y = Math.min(y0, y1);
      const inset = Math.max(12, (scroller.clientHeight - Math.abs(y1 - y0)) / 2);
      const scrollerTop = scroller === scrollRoot ? 0 : scroller.getBoundingClientRect().top;
      scroller.scrollTo({
        top: scroller.scrollTop + surface.element.getBoundingClientRect().top - scrollerTop + y - inset,
        behavior: "instant"
      });
    } else if (scroller) {
      const [, offset] = Number.isFinite(destination.top) ? surface.pdfToViewportPoint(destination.left ?? 0, destination.top) : [0, 0];
      const top = scroller.scrollTop + surface.element.getBoundingClientRect().top - (scroller === scrollRoot ? 0 : scroller.getBoundingClientRect().top);
      scroller.scrollTo({ top: top + offset - 12 });
    } else {
      surface.element.scrollIntoView({ block: "start" });
    }
    if (ready) destination = null;
  }
  function renderPages(pdf, current) {
    const list = document.createElement("ol");
    list.className = "rpdf-nav-pages";
    observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        observer.unobserve(entry.target);
        const page = Number(entry.target.dataset.page);
        void renderThumbnail(pdf, page, entry.target, () => current === generation).catch(() => {
        });
      }
    }, { root: content, rootMargin: "100px 0px" });
    for (let page = 1; page <= pdf.numPages; page += 1) {
      const row = document.createElement("li");
      const button = control("Page " + page, () => choose({ page }));
      const canvas = document.createElement("canvas");
      canvas.width = 112;
      canvas.height = 146;
      canvas.dataset.page = String(page);
      canvas.setAttribute("aria-hidden", "true");
      button.prepend(canvas);
      row.append(button);
      list.append(row);
      observer.observe(canvas);
    }
    pagePanel.replaceChildren(list);
  }
  async function documentReady(pdf, current) {
    if (current !== generation) return;
    renderPages(pdf, current);
    const items = await pdf.getOutline();
    const list = await renderPdfOutline(pdf, items ?? [], choose);
    if (current !== generation) return;
    bookmarkPanel.replaceChildren(list);
    if (!list.childElementCount) bookmarkPanel.textContent = "This PDF has no bookmarks.";
  }
  const runtime = {
    ...pdfjs,
    getDocument(...args) {
      const task = pdfjs.getDocument(...args);
      const current = ++generation;
      ready = false;
      destination = null;
      surfaces.clear();
      observer?.disconnect();
      pagePanel.textContent = "Loading pages\u2026";
      bookmarkPanel.textContent = "Loading bookmarks\u2026";
      task.promise.then((pdf) => {
        void documentReady(pdf, current).catch(() => {
          if (current === generation) bookmarkPanel.textContent = "Bookmarks unavailable.";
        });
        if (current === generation && onDocument) onDocument(pdf);
      }, () => {
        if (current !== generation) return;
        pagePanel.textContent = "Pages unavailable.";
        bookmarkPanel.textContent = "Bookmarks unavailable.";
      });
      return task;
    }
  };
  return {
    runtime,
    goTo: choose,
    pageRendered(page, surface) {
      surfaces.set(page, surface);
      if (destination?.page === page) jump();
    },
    finishRender() {
      ready = true;
      jump();
    },
    destroy() {
      generation += 1;
      events.abort();
      observer?.disconnect();
      surfaces.clear();
      container.replaceChildren();
      container.hidden = true;
    }
  };
}
function closestScrollContainer(element2) {
  for (let parent = element2.parentElement; parent; parent = parent.parentElement) {
    if (["auto", "scroll"].includes(getComputedStyle(parent).overflowY)) return parent;
  }
  return null;
}
async function renderThumbnail(pdf, number2, canvas, isCurrent) {
  const page = await pdf.getPage(number2);
  if (!isCurrent() || !canvas.isConnected) return;
  const view = page.getViewport({ scale: 1 });
  const viewport = page.getViewport({ scale: Math.min(112 / view.width, 146 / view.height) });
  canvas.width = Math.ceil(viewport.width);
  canvas.height = Math.ceil(viewport.height);
  await page.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
}
async function renderPdfOutline(pdf, items, choose) {
  const list = document.createElement("ul");
  list.className = "rpdf-nav-bookmarks";
  for (const item of items) {
    const dest = typeof item.dest === "string" ? await pdf.getDestination(item.dest) : item.dest;
    const row = document.createElement("li");
    const target = await pdfOutlineTarget(pdf, dest);
    const title = document.createElement(target ? "button" : "span");
    title.textContent = item.title;
    if (target) {
      title.type = "button";
      title.addEventListener("click", () => choose(target));
    }
    row.append(title);
    if (item.items?.length) row.append(await renderPdfOutline(pdf, item.items, choose));
    list.append(row);
  }
  return list;
}
async function pdfOutlineTarget(pdf, dest) {
  if (!Array.isArray(dest)) return null;
  const [ref, mode, left, top] = dest;
  try {
    const index = Number.isInteger(ref) ? ref : ref ? await pdf.getPageIndex(ref) : -1;
    if (index < 0 || index >= pdf.numPages) return null;
    return {
      page: index + 1,
      left: mode?.name === "XYZ" ? left : null,
      top: mode?.name === "XYZ" ? top : mode?.name === "FitH" ? left : null
    };
  } catch {
    return null;
  }
}
function bindPdfContextMenu({
  ContextMenu,
  container,
  scrollContainer = container,
  canOpen = () => true,
  items = () => [],
  pan = true,
  copy = true,
  zoom
}) {
  const pdf = container;
  const reader = scrollContainer;
  const doc = reader.ownerDocument;
  const listeners = new AbortController();
  const { signal } = listeners;
  let opener;
  let commands;
  const menu = new ContextMenu({
    items: () => commands,
    onOpen() {
      const element2 = doc.body.lastElementChild;
      element2.classList.add("rpdf-context-menu");
      element2.setAttribute("aria-label", "PDF page actions");
      element2.querySelector("[role=menuitem]:not(:disabled)")?.focus({ preventScroll: true });
    },
    onClose() {
      if (doc.activeElement === doc.body) opener?.focus({ preventScroll: true });
    }
  });
  function open(target, x, y, point) {
    if (!canOpen() || target.closest("a[href]")) return false;
    menu.close();
    const selection = doc.getSelection();
    const text2 = selection?.anchorNode && pdf.contains(selection.anchorNode) && pdf.contains(selection.focusNode) ? selection.toString() : "";
    commands = [];
    if (copy && text2.trim() && doc.defaultView.navigator.clipboard) {
      commands.push({ label: "Copy text", onSelect: () => {
        void doc.defaultView.navigator.clipboard.writeText(text2).catch(() => doc.execCommand("copy"));
      } });
    }
    commands.push(...items(target, point));
    if (pan) {
      if (commands.length) commands.push({ kind: "divider" });
      const hand = reader.hasAttribute("data-pdf-pan");
      commands.push(
        { label: "Hand tool", disabled: hand, onSelect: () => {
          selection?.removeAllRanges();
          reader.setAttribute("data-pdf-pan", "");
        } },
        { label: "Select text", disabled: !hand, onSelect: () => reader.removeAttribute("data-pdf-pan") }
      );
    }
    if (zoom) {
      if (commands.length) commands.push({ kind: "divider" });
      commands.push(
        { label: "Zoom in", shortcut: "Ctrl + +", onSelect: () => zoom("in", point) },
        { label: "Zoom out", shortcut: "Ctrl + \u2212", onSelect: () => zoom("out", point) },
        { label: "Fit width", shortcut: "Ctrl + 0", onSelect: () => zoom("reset", point) }
      );
    }
    if (!commands.length) return false;
    opener = target.closest("button") || reader;
    menu.openAt(x, y, target);
    return true;
  }
  pdf.addEventListener("contextmenu", (event) => {
    const point = { x: event.clientX, y: event.clientY };
    if (event.target.closest(".stx-pdf-page") && open(event.target, point.x, point.y, point)) {
      event.preventDefault();
    }
  }, { signal });
  reader.addEventListener("keydown", (event) => {
    if (event.key !== "ContextMenu" && !(event.shiftKey && event.key === "F10")) return;
    const { left, bottom } = event.target.getBoundingClientRect();
    const y = Math.min(bottom, reader.getBoundingClientRect().bottom) - 8;
    if (open(event.target, left + 8, y)) event.preventDefault();
  }, { signal });
  let drag;
  reader.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || !reader.hasAttribute("data-pdf-pan")) return;
    drag = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      left: reader.scrollLeft,
      top: reader.scrollTop
    };
    reader.setPointerCapture(event.pointerId);
    reader.setAttribute("data-pdf-panning", "");
    event.preventDefault();
  }, { signal, capture: true });
  reader.addEventListener("pointermove", (event) => {
    if (drag?.id !== event.pointerId) return;
    reader.scrollTo({
      left: drag.left + drag.x - event.clientX,
      top: drag.top + drag.y - event.clientY,
      behavior: "instant"
    });
  }, { signal });
  reader.addEventListener("lostpointercapture", () => {
    drag = null;
    reader.removeAttribute("data-pdf-panning");
  }, { signal });
  reader.addEventListener("click", (event) => {
    if (!reader.hasAttribute("data-pdf-pan") || event.detail === 0) return;
    event.preventDefault();
    event.stopPropagation();
  }, { signal, capture: true });
  return () => {
    listeners.abort();
    reader.removeAttribute("data-pdf-pan");
    reader.removeAttribute("data-pdf-panning");
    menu.destroy();
  };
}

// src/scitex_live_paper/_django/static/live_paper/js/page-tone.js
var GRID = 40;
var DARK = 100;
var SHARE = 0.8;
function isDarkPage(canvas) {
  const small = document.createElement("canvas");
  small.width = small.height = GRID;
  const context = small.getContext("2d", { willReadFrequently: true });
  if (!context || !canvas.width || !canvas.height) return false;
  context.drawImage(canvas, 0, 0, GRID, GRID);
  const { data } = context.getImageData(0, 0, GRID, GRID);
  let edge = 0;
  let dark = 0;
  for (let y = 0; y < GRID; y += 1) {
    for (let x = 0; x < GRID; x += 1) {
      if (x && y && x < GRID - 1 && y < GRID - 1) continue;
      const at = (y * GRID + x) * 4;
      edge += 1;
      if (0.299 * data[at] + 0.587 * data[at + 1] + 0.114 * data[at + 2] < DARK) dark += 1;
    }
  }
  return dark / edge > SHARE;
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-pages.js
var PREVIEW_RATIO = 0.75;
var PREVIEW_MAX_PIXELS = 6e5;
var REST_MS = 120;
var SETTLE_MS = 300;
function createPagedPdfViewer(createPdfViewer, { margin = 1, keep = 1.5 } = {}) {
  if (typeof createPdfViewer !== "function") throw new TypeError("SDK PDF factory required");
  return (options) => new PagedPdfViewer(createPdfViewer, options, margin, keep);
}
var PagedPdfViewer = class {
  constructor(factory, options, margin, keep) {
    this.factory = factory;
    this.options = options;
    this.container = options.container;
    this.hooks = options.hooks ?? {};
    this.runtime = options.pdfjs;
    this.scale = options.scale ?? null;
    this.margins = { visible: 0, near: margin, kept: keep };
    this.interactive = true;
    this.tool = options.tool;
    this.marks = [];
    this.epoch = 0;
    this.doc = null;
    this.pages = [];
    this.slots = [];
    this.live = /* @__PURE__ */ new Map();
    this.retired = /* @__PURE__ */ new Set();
    this.zones = { visible: /* @__PURE__ */ new Set(), near: /* @__PURE__ */ new Set(), kept: /* @__PURE__ */ new Set() };
    this.observers = [];
    this.running = null;
    this.lastScroll = -Infinity;
    this.destroyed = false;
  }
  async load(src) {
    const epoch = ++this.epoch;
    const runtime = this.runtime;
    if (!runtime?.getDocument) throw new TypeError("pdf.js runtime required (options.pdfjs)");
    if (!runtime.GlobalWorkerOptions.workerSrc && this.options.workerSrc) {
      runtime.GlobalWorkerOptions.workerSrc = this.options.workerSrc;
    }
    const params = typeof src === "string" || src instanceof URL ? { url: String(src) } : { data: src };
    const doc = await runtime.getDocument(params).promise;
    const pages = epoch === this.epoch && !this.destroyed ? await Promise.all(Array.from({ length: doc.numPages }, (_, index) => doc.getPage(index + 1))) : null;
    if (!pages || epoch !== this.epoch || this.destroyed) {
      await doc.destroy();
      return;
    }
    this.teardown();
    const previous = this.doc;
    this.doc = doc;
    this.pages = pages;
    if (previous) void previous.destroy();
    if (!this.scale) this.scale = this.fitScale() ?? 1.5;
    this.layout();
    this.observe();
    await this.pump();
  }
  /**
   * Page scale at which the first page fills the container's content width,
   * or, given `options.fitHeight()` (the height a page may take), the scale at
   * which the whole page fits: no scrolling inside a page.
   */
  fitScale() {
    const page = this.pages[0];
    if (!page) return null;
    const style = getComputedStyle(this.container);
    const width = this.container.clientWidth - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0);
    const natural = page.getViewport({ scale: 1 });
    let scale = width / natural.width;
    const height = this.options.fitHeight?.();
    if (height > 0) scale = Math.min(scale, height / natural.height);
    return width > 0 && Number.isFinite(scale) ? scale : null;
  }
  /** One slot per page: a preview canvas (once drawn) under the SDK's render box. */
  layout() {
    const fragment = document.createDocumentFragment();
    this.slots = this.pages.map((_page, index) => {
      const element2 = document.createElement("div");
      element2.className = "lp-pdf-page-slot";
      element2.dataset.page = String(index + 1);
      Object.assign(element2.style, { position: "relative", margin: "0 auto" });
      const render = document.createElement("div");
      render.className = "lp-pdf-page-render";
      element2.append(render);
      fragment.append(element2);
      return { element: element2, render, preview: null };
    });
    this.container.replaceChildren(fragment);
    this.sizeSlots();
  }
  sizeSlots() {
    this.slots.forEach((slot, index) => {
      const viewport = this.pages[index].getViewport({ scale: this.scale });
      slot.viewport = viewport;
      slot.element.style.width = `${viewport.width}px`;
      slot.element.style.height = `${viewport.height}px`;
      this.hooks.onPageLayout?.(index + 1, { width: viewport.width, height: viewport.height, scale: this.scale }, {
        element: slot.element,
        pdfToViewportPoint: (x, y) => viewport.convertToViewportPoint(x, y),
        pdfToViewportRect: (rect) => viewport.convertToViewportRectangle(rect),
        viewportToPdfPoint: (x, y) => viewport.convertToPdfPoint(x, y)
      });
    });
  }
  /** Track which slots are visible, near (render) and kept, per scroll container. */
  observe() {
    for (const observer of this.observers) observer.disconnect();
    for (const zone of Object.values(this.zones)) zone.clear();
    const scroller = this.scroller = scrollParent(this.container);
    this.listeners?.abort();
    this.listeners = new AbortController();
    (scroller ?? window).addEventListener(
      "scroll",
      () => {
        this.lastScroll = performance.now();
      },
      { passive: true, signal: this.listeners.signal }
    );
    const view = scroller?.getBoundingClientRect() ?? { top: 0, bottom: innerHeight };
    const rects = this.slots.map((slot) => slot.element.getBoundingClientRect());
    this.observers = Object.entries(this.margins).map(([name, margin]) => {
      const zone = this.zones[name];
      const reach = (view.bottom - view.top) * margin;
      rects.forEach((rect, index) => {
        if (rect.bottom >= view.top - reach && rect.top <= view.bottom + reach) zone.add(index + 1);
      });
      const observer = new IntersectionObserver((entries) => {
        for (const entry of entries) {
          const page = Number(entry.target.dataset.page);
          if (entry.isIntersecting) zone.add(page);
          else zone.delete(page);
        }
        if (name === "kept") {
          for (const page of this.live.keys()) {
            if (!zone.has(page)) this.retired.add(page);
          }
        }
        void this.pump();
      }, { root: scroller, rootMargin: `${margin * 100}% 0px` });
      for (const slot of this.slots) observer.observe(slot.element);
      return observer;
    });
  }
  /** Do the next piece of page work whenever the reader is not scrolling. */
  pump() {
    if (this.running) return this.running;
    const epoch = this.epoch;
    this.running = (async () => {
      for (; ; ) {
        await this.scrollRest(REST_MS);
        const job = epoch === this.epoch && !this.destroyed ? this.nextJob() : null;
        if (!job) break;
        if (job.heavy && performance.now() - this.lastScroll < SETTLE_MS) {
          await this.scrollRest(SETTLE_MS);
          continue;
        }
        await job.run();
      }
    })().finally(() => {
      this.running = null;
    });
    return this.running;
  }
  async scrollRest(quiet) {
    for (let wait = quiet - (performance.now() - this.lastScroll); wait > 0; wait = quiet - (performance.now() - this.lastScroll)) {
      await new Promise((resolve) => setTimeout(resolve, wait));
    }
  }
  nextJob() {
    const { visible, near, kept } = this.zones;
    const blurred = (page) => this.live.get(page)?.scale !== this.scale;
    const bare = (page) => !this.slots[page - 1]?.preview;
    const every = this.slots.map((_slot, index) => index + 1);
    const choose = (pages, test) => this.nearest([...pages].filter(test));
    const sharpen = (page) => page && { heavy: true, run: () => this.mount(page) };
    const preview = (page) => page && { heavy: false, run: () => this.drawPreview(page) };
    for (const page of this.retired) {
      if (kept.has(page) || !this.live.has(page)) this.retired.delete(page);
    }
    const retiring = this.retired.values().next().value;
    return sharpen(choose(visible, blurred)) || retiring && { heavy: true, run: () => this.release(retiring) } || preview(choose(kept, bare)) || sharpen(choose(near, blurred)) || preview(choose(every, bare)) || null;
  }
  /** The page among `pages` whose slot is nearest the middle of the visible area. */
  nearest(pages) {
    if (pages.length < 2) return pages[0];
    const scroller = this.scroller;
    const bounds = scroller ? scroller.getBoundingClientRect() : { top: 0, bottom: innerHeight };
    const middle = (bounds.top + bounds.bottom) / 2;
    const distance = (page) => {
      const rect = this.slots[page - 1].element.getBoundingClientRect();
      return Math.abs((rect.top + rect.bottom) / 2 - middle);
    };
    return pages.sort((a, b) => distance(a) - distance(b))[0];
  }
  /** A preview canvas sized for the slot's current CSS box. */
  previewCanvas(page) {
    const { width, height } = this.slots[page - 1].viewport;
    const ratio = Math.min(PREVIEW_RATIO, Math.sqrt(PREVIEW_MAX_PIXELS / (width * height)));
    const canvas = document.createElement("canvas");
    canvas.className = "lp-pdf-page-preview";
    canvas.width = Math.max(1, Math.round(width * ratio));
    canvas.height = Math.max(1, Math.round(height * ratio));
    canvas.setAttribute("aria-hidden", "true");
    return { canvas, ratio };
  }
  showPreview(page, canvas) {
    const slot = this.slots[page - 1];
    if (!slot || slot.preview) return;
    slot.preview = canvas;
    if (isDarkPage(canvas)) {
      slot.element.dataset.paper = "dark";
      this.hooks.onDarkPage?.(page);
    }
    slot.element.prepend(canvas);
  }
  /** Draw a page's preview with PDF.js, holding each chunk while the reader scrolls. */
  async drawPreview(page) {
    const epoch = this.epoch;
    const proxy = this.pages[page - 1];
    const { canvas, ratio } = this.previewCanvas(page);
    const task = proxy.render({
      canvasContext: canvas.getContext("2d"),
      viewport: proxy.getViewport({ scale: this.scale * ratio })
    });
    task.onContinue = (proceed) => {
      if (performance.now() - this.lastScroll < REST_MS) void this.scrollRest().then(proceed);
      else proceed();
    };
    try {
      await task.promise;
    } catch (error) {
      if (error?.name !== "RenderingCancelledException") console.warn("[pdf-pages] preview " + page + " failed", error);
      if (this.slots[page - 1] && !this.slots[page - 1].preview) this.slots[page - 1].preview = "failed";
      return;
    }
    if (epoch === this.epoch && !this.destroyed) this.showPreview(page, canvas);
  }
  /** A sharp page just rendered: take its preview from it rather than drawing one. */
  previewFrom(page, surface) {
    if (this.slots[page - 1]?.preview) return;
    const source = surface?.element?.querySelector("canvas");
    if (!source?.width) return;
    const { canvas } = this.previewCanvas(page);
    canvas.getContext("2d")?.drawImage(source, 0, 0, canvas.width, canvas.height);
    this.showPreview(page, canvas);
  }
  async mount(page) {
    const scale = this.scale;
    let live = this.live.get(page);
    try {
      if (live) {
        live.scale = scale;
        await live.renderer.setScale(scale);
        return;
      }
      const renderer = this.factory({
        ...this.options,
        src: void 0,
        container: this.slots[page - 1].render,
        pdfjs: this.pageRuntime(page),
        scale,
        // This list decides when the page renders and when it goes: the
        // one-page renderer draws its page at once and keeps it.
        eager: true,
        hooks: {
          ...this.hooks,
          onPageRender: (_one, viewport, surface) => {
            this.previewFrom(page, surface);
            this.hooks.onPageRender?.(page, viewport, surface);
          },
          onPenInput: (input) => this.hooks.onPenInput?.({ ...input, page }),
          onRegionSelect: (region) => this.hooks.onRegionSelect?.({ ...region, page }),
          onMarksChange: void 0,
          // The slot already reported this page's layout (sizeSlots). The
          // one-page renderer numbers its page 1, so passing the hook on
          // would file page N's surface as page 1 (a jump to a mark on page 1
          // then scrolled to the last page rendered).
          onPageLayout: void 0
        }
      });
      renderer.scrollToPage = (target) => this.scrollToPage(target);
      renderer.setInteractive?.(this.interactive);
      if (this.tool) renderer.setTool?.(this.tool);
      renderer.setMarks?.(this.marksFor(page));
      live = { renderer, scale };
      this.live.set(page, live);
      await renderer.load("page-" + page);
    } catch (error) {
      if (this.live.get(page) === live) this.release(page);
      console.warn("[pdf-pages] page " + page + " failed to render", error);
    }
  }
  release(page) {
    this.retired.delete(page);
    const live = this.live.get(page);
    if (!live) return;
    this.live.delete(page);
    live.renderer.destroy();
    try {
      this.pages[page - 1]?.cleanup();
    } catch {
    }
  }
  /** A pdf.js runtime whose document is the loaded document's one page. */
  pageRuntime(page) {
    const doc = this.doc;
    const proxy = this.pages[page - 1];
    const view = {
      numPages: 1,
      getPage: async () => proxy,
      getDestination: (name) => doc.getDestination(name),
      getPageIndex: (ref) => doc.getPageIndex(ref),
      destroy: async () => {
      }
    };
    return { ...this.runtime, getDocument: () => ({ promise: Promise.resolve(view) }) };
  }
  getScale() {
    return this.scale;
  }
  /**
   * Resize every slot to `scale` now, synchronously, and start rendering the
   * visible pages without waiting for them. A caller that keeps the reading
   * position corrects the scroll right after this, before anything is
   * awaited, so a jump the reader makes meanwhile is never undone. Previews
   * stretch with their slots; sharp pages re-render.
   */
  resize(scale) {
    if (!(scale > 0) || !this.doc) return false;
    if (Math.abs(scale - this.scale) > 1e-4) {
      this.scale = scale;
      this.sizeSlots();
    }
    void this.pump();
    return true;
  }
  async setScale(scale) {
    if (this.resize(scale)) await this.pump();
  }
  async fitWidth() {
    const scale = this.fitScale();
    if (scale) await this.setScale(scale);
  }
  scrollToPage(page) {
    this.slots[page - 1]?.element.scrollIntoView({ block: "start" });
  }
  setInteractive(enabled) {
    this.interactive = enabled;
    for (const live of this.live.values()) live.renderer.setInteractive?.(enabled);
  }
  setTool(tool) {
    this.tool = tool;
    for (const live of this.live.values()) live.renderer.setTool?.(tool);
  }
  setMarks(marks) {
    this.marks = marks.map((mark) => ({ ...mark }));
    for (const [page, live] of this.live) live.renderer.setMarks?.(this.marksFor(page));
    this.hooks.onMarksChange?.(this.getMarks());
  }
  getMarks() {
    return this.marks.map((mark) => ({ ...mark }));
  }
  marksFor(page) {
    return this.marks.filter((mark) => mark.page === page).map((mark) => ({ ...mark, page: 1 }));
  }
  setPalette(palette) {
    for (const live of this.live.values()) live.renderer.setPalette?.(palette);
  }
  teardown() {
    for (const observer of this.observers) observer.disconnect();
    this.observers = [];
    this.listeners?.abort();
    for (const page of [...this.live.keys()]) this.release(page);
    for (const zone of Object.values(this.zones)) zone.clear();
    this.slots = [];
  }
  destroy() {
    if (this.destroyed) return;
    this.destroyed = true;
    this.epoch++;
    this.teardown();
    if (this.doc) void this.doc.destroy();
    this.doc = null;
    this.pages = [];
    this.container.replaceChildren();
  }
};
function scrollParent(element2) {
  for (let node = element2.parentElement; node; node = node.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(node).overflowY)) return node;
  }
  return null;
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-search.js
function pageIndex(items) {
  let text2 = "";
  const parts = [];
  for (const item of items) {
    if (typeof item?.str !== "string" || !item.str) continue;
    if (text2) text2 += " ";
    const [, , , d, x, y] = item.transform || [1, 0, 0, 1, 0, 0];
    const height = item.height || Math.abs(d) || 10;
    parts.push({
      start: text2.length,
      end: text2.length + item.str.length,
      x,
      y,
      width: item.width || 0,
      height
    });
    text2 += item.str;
  }
  return { text: text2.toLowerCase(), parts };
}
function pageMatches(index, query) {
  const needle = query.trim().toLowerCase();
  if (!needle) return [];
  const found = [];
  for (let at = index.text.indexOf(needle); at >= 0; at = index.text.indexOf(needle, at + 1)) {
    const end = at + needle.length;
    const rects = [];
    for (const p of index.parts) {
      if (p.end <= at || p.start >= end) continue;
      const span = p.end - p.start || 1;
      const from = (Math.max(at, p.start) - p.start) / span;
      const to = (Math.min(end, p.end) - p.start) / span;
      rects.push([
        p.x + p.width * from,
        p.y - p.height * 0.25,
        p.x + p.width * to,
        p.y + p.height * 0.9
      ]);
    }
    if (rects.length) found.push({ rects });
  }
  return found;
}
function el(tag, attrs = {}, text2) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text2 !== void 0) node.textContent = text2;
  return node;
}
function createPdfSearch({ host, scope, goTo }) {
  let pdf = null;
  let indexes = null;
  let matches = [];
  let current = -1;
  const surfaces = /* @__PURE__ */ new Map();
  const box = el("div", { class: "lp-pdf-search", role: "search", hidden: "" });
  const input = el("input", {
    type: "search",
    "aria-label": t("Search in the PDF"),
    placeholder: t("Search in the PDF"),
    autocomplete: "off"
  });
  const count = el("span", { class: "lp-pdf-search-count", "aria-live": "polite" });
  const prev = el("button", { type: "button", "aria-label": t("Previous match"), title: t("Previous match") + " (Shift+Enter)" }, "\u2191");
  const next = el("button", { type: "button", "aria-label": t("Next match"), title: t("Next match") + " (Enter)" }, "\u2193");
  const close = el("button", { type: "button", "aria-label": t("Close search"), title: t("Close search") + " (Esc)" }, "\xD7");
  box.append(input, count, prev, next, close);
  host.append(box);
  async function ensureIndex() {
    if (indexes || !pdf) return indexes;
    const all = [];
    for (let n = 1; n <= pdf.numPages; n += 1) {
      const page = await pdf.getPage(n);
      all.push(pageIndex((await page.getTextContent()).items));
    }
    indexes = all;
    return indexes;
  }
  function paint(pageNumber) {
    const surface = surfaces.get(pageNumber);
    if (!surface?.element || typeof surface.pdfToViewportRect !== "function") return;
    surface.element.querySelector(":scope > .lp-pdf-search-layer")?.remove();
    const mine = matches.filter((m) => m.page === pageNumber);
    if (!mine.length) return;
    const layer = el("div", { class: "lp-pdf-search-layer", "aria-hidden": "true" });
    for (const m of mine) {
      for (const rect of m.rects) {
        const [x0, y0, x1, y1] = surface.pdfToViewportRect(rect);
        const mark = el("div", { class: "lp-pdf-search-hit" });
        if (m === matches[current]) mark.classList.add("lp-pdf-search-current");
        Object.assign(mark.style, {
          left: `${Math.min(x0, x1)}px`,
          top: `${Math.min(y0, y1)}px`,
          width: `${Math.abs(x1 - x0)}px`,
          height: `${Math.abs(y1 - y0)}px`
        });
        layer.append(mark);
      }
    }
    surface.element.append(layer);
  }
  function paintAll() {
    for (const page of surfaces.keys()) paint(page);
  }
  function show2(i) {
    if (!matches.length) {
      current = -1;
      count.textContent = input.value.trim() ? t("No matches") : "";
      paintAll();
      return;
    }
    current = (i + matches.length) % matches.length;
    count.textContent = `${current + 1} / ${matches.length}`;
    paintAll();
    const m = matches[current];
    goTo({ page: m.page, bbox: m.rects[0] });
  }
  async function run() {
    const query = input.value;
    const all = await ensureIndex();
    if (!all || query !== input.value) return;
    matches = all.flatMap((index, i) => pageMatches(index, query).map((m) => ({ ...m, page: i + 1 })));
    show2(0);
  }
  function open() {
    box.hidden = false;
    input.focus();
    input.select();
    if (input.value) void run();
  }
  function hide() {
    box.hidden = true;
    matches = [];
    current = -1;
    paintAll();
    scope?.focus?.();
  }
  let pending;
  input.addEventListener("input", () => {
    clearTimeout(pending);
    pending = setTimeout(() => void run(), 150);
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      show2(current + (event.shiftKey || event.key === "ArrowUp" ? -1 : 1));
    } else if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      hide();
    }
  });
  prev.addEventListener("click", () => show2(current - 1));
  next.addEventListener("click", () => show2(current + 1));
  close.addEventListener("click", hide);
  document.addEventListener("keydown", (event) => {
    if (typeof event.key !== "string" || !(event.ctrlKey || event.metaKey) || event.altKey) return;
    const key = event.key.toLowerCase();
    const inPaper = scope && event.target instanceof Node && scope.contains(event.target);
    if (key === "k" || key === "f" && inPaper) {
      event.preventDefault();
      open();
    }
  });
  return {
    open,
    documentLoaded(doc) {
      pdf = doc;
      indexes = null;
      matches = [];
      current = -1;
      if (!box.hidden && input.value) void run();
    },
    pageRendered(page, surface) {
      surfaces.set(page, surface);
      paint(page);
    }
  };
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-evidence-pane.js
const CLAIM = ".lp-rich-overlay";
const CITATION = '[data-stx-pdf-layer="links"] > a[data-citation-key]';
const SOURCE_MARK = CLAIM + ", " + CITATION;
const PREVIEW_DELAY = 250;

function bindEvidencePane(container, evidenceFor) {
  const listeners = new AbortController();
  const { signal } = listeners;
  const preview = createOverlayPreview(container, {
    compact: true,
    render: (content, evidence) => evidence.render(content),
  });
  let lastScroll = -Infinity;
  let timer;
  let keyboardPreview = false;

  function enter(anchor, fromKeyboard) {
    if (container.closest("[data-pdf-pan]")) return;
    const evidence = evidenceFor(anchor);
    if (!evidence && (fromKeyboard || !anchor.matches(CLAIM))) return;
    keyboardPreview = fromKeyboard;
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (anchor.isConnected && anchor.matches(fromKeyboard ? ":focus-visible" : ":hover")) {
        if (evidence) preview.show(anchor, evidence);
        else selectClaim(anchor, true);
      }
    }, evidence ? PREVIEW_DELAY : 160);
  }

  function leave(anchor, relatedTarget) {
    clearTimeout(timer);
    if (!relatedTarget?.closest?.(".lp-compact-preview")) preview.leave(anchor);
  }

  function selectClaim(anchor, preview) {
    container.dispatchEvent(new CustomEvent("live-paper:claim", {
      bubbles: true,
      detail: { id: anchor.dataset.overlayId, preview },
    }));
  }

  container.ownerDocument.addEventListener("scroll", (event) => {
    if (!event.target.contains?.(container)) return;
    lastScroll = performance.now();
    if (!keyboardPreview) clearTimeout(timer);
  }, { capture: true, passive: true, signal });
  container.addEventListener("pointerenter", (event) => {
    const anchor = event.target;
    if (anchor.matches?.(CLAIM)) event.stopImmediatePropagation();
    if (event.pointerType === "mouse" && performance.now() - lastScroll >= 120
        && anchor.matches?.(SOURCE_MARK)) enter(anchor, false);
  }, { capture: true, signal });
  container.addEventListener("pointerleave", (event) => {
    if (event.target.matches?.(SOURCE_MARK)) leave(event.target, event.relatedTarget);
  }, { capture: true, signal });
  container.addEventListener("focus", (event) => {
    const anchor = event.target;
    if (anchor.matches?.(CLAIM)) event.stopImmediatePropagation();
    if (anchor.matches?.(SOURCE_MARK) && anchor.matches(":focus-visible")) enter(anchor, true);
  }, { capture: true, signal });
  container.addEventListener("blur", (event) => {
    if (event.target.matches?.(SOURCE_MARK)) leave(event.target, event.relatedTarget);
  }, { capture: true, signal });
  container.addEventListener("click", (event) => {
    const anchor = event.target.closest?.(SOURCE_MARK);
    if (!anchor) return;
    clearTimeout(timer);
    preview.close();
    if (!anchor.matches(CLAIM)) return;
    event.stopImmediatePropagation();
    for (const current of container.querySelectorAll(`${CLAIM}[aria-current="true"]`)) {
      current.removeAttribute("aria-current");
    }
    anchor.setAttribute("aria-current", "true");
    selectClaim(anchor, false);
  }, { capture: true, signal });
  container.ownerDocument.addEventListener("keydown", (event) => {
    if (event.key === "Escape") clearTimeout(timer);
  }, { signal });
  container.addEventListener("live-paper:document", () => {
    clearTimeout(timer);
    preview.close();
  }, { signal });
  return () => {
    clearTimeout(timer);
    preview.close();
    listeners.abort();
  };
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-order.js
var STATE_ORDER = ["not_supported", "not_checkable", "no_evidence_graph", "declared_exception", "supported"];
function evidenceIndex(packet) {
  const index = /* @__PURE__ */ new Map();
  for (const entry of [...packet?.needs_inspection ?? [], ...packet?.declared ?? [], ...packet?.supported ?? []]) {
    if (entry && typeof entry.claim_id === "string") index.set(entry.claim_id, entry);
  }
  return index;
}
function inspectionOrder(packet) {
  return (packet?.needs_inspection ?? []).map((entry) => entry.claim_id);
}
function validAnchor(anchor) {
  return Number.isInteger(anchor?.page) && Array.isArray(anchor.bbox) && anchor.bbox.length === 4 && anchor.bbox.every(Number.isFinite);
}
function placeOf(claim) {
  const main = claim?.anchor ?? claim?.extras?.anchor;
  if (validAnchor(main)) return { anchor: main, part: 0 };
  const supplement = claim?.supplementary_anchor ?? claim?.extras?.supplementary_anchor;
  return validAnchor(supplement) ? { anchor: supplement, part: 1 } : null;
}
function readingOrder(claims) {
  const placed = claims.map((claim, position) => {
    const place = placeOf(claim);
    return { claim, position, anchor: place?.anchor, part: place?.part };
  });
  placed.sort((a, b) => {
    if (!a.anchor || !b.anchor) return (a.anchor ? 0 : 1) - (b.anchor ? 0 : 1) || a.position - b.position;
    return a.part - b.part || a.anchor.page - b.anchor.page || b.anchor.bbox[3] - a.anchor.bbox[3] || a.anchor.bbox[0] - b.anchor.bbox[0] || a.position - b.position;
  });
  return placed.map((item) => item.claim.claim_id);
}
function listOrder(claims, index) {
  const reading = new Map(readingOrder(claims).map((id, at) => [id, at]));
  const rank = (claim) => {
    const state = index.get(claim.claim_id)?.state;
    const at = STATE_ORDER.indexOf(state);
    return at < 0 ? STATE_ORDER.length : at;
  };
  return [...claims].sort((a, b) => rank(a) - rank(b) || reading.get(a.claim_id) - reading.get(b.claim_id));
}
function step(order, id, delta) {
  if (!order.length) return null;
  const at = order.indexOf(id);
  if (at < 0) return delta > 0 ? order[0] : order[order.length - 1];
  const next = at + delta;
  return next >= 0 && next < order.length ? order[next] : null;
}
function nextInspection(order, id) {
  if (!order.length) return null;
  const next = order[(order.indexOf(id) + 1) % order.length];
  return next === id ? null : next;
}
var english = (text2, vars = {}) => text2.replace(/\{(\w+)\}/g, (match, name) => name in vars ? String(vars[name]) : match);
function positionText(readingIds, inspectionIds, id, t2 = english) {
  const reading = readingIds.indexOf(id);
  const inspection = inspectionIds.indexOf(id);
  const where = reading < 0 ? t2("Not in the claim list") : t2("Claim {n} of {total} in reading order", { n: reading + 1, total: readingIds.length });
  const need = inspection >= 0 ? t2("{n} of {total} needing inspection", { n: inspection + 1, total: inspectionIds.length }) : t2("{n} need inspection", { n: inspectionIds.length });
  return `${where} \xB7 ${need}`;
}
function claimHash(id) {
  return "#claim-" + encodeURIComponent(id);
}
function claimIdFromHash(hash, ids) {
  if (typeof hash !== "string" || !hash.startsWith("#claim-")) return null;
  let id = hash.slice(7);
  try {
    id = decodeURIComponent(id);
  } catch {
  }
  return ids.includes(id) ? id : null;
}
var SHORT_STATE = {
  supported: "Supported",
  not_supported: "Not supported",
  not_checkable: "Not checkable",
  no_evidence_graph: "No graph",
  declared_exception: "Declared by hand"
};
function shortStateLabel(entry) {
  const name = SHORT_STATE[entry?.state] ?? entry?.label ?? entry?.state ?? "";
  return entry?.symbol ? `${entry.symbol} ${name}` : name;
}
var FRACTION_KEYS = [["n", "N"], ["k", "n"], ["numerator", "denominator"], ["count", "total"]];
function scalarText(value) {
  if (value === null || value === void 0) return "null";
  if (typeof value === "number" || typeof value === "string" || typeof value === "boolean") return String(value);
  return displayValue(value) ?? "";
}
function displayValue(value, statedText) {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const keys = Object.keys(value);
    if (keys.length === 1 && keys[0] === "value") return displayValue(value.value, statedText);
    if (!keys.length) return null;
    const parts = keys.map((key) => scalarText(value[key]));
    if (typeof statedText === "string" && parts.every((part) => part && statedText.includes(part))) {
      return statedText.trim();
    }
    for (const [top, bottom] of FRACTION_KEYS) {
      if (keys.length === 2 && keys.includes(top) && keys.includes(bottom)) {
        return `${scalarText(value[top])}/${scalarText(value[bottom])}`;
      }
    }
    return keys.map((key) => `${key} = ${scalarText(value[key])}`).join(", ");
  }
  if (Array.isArray(value)) return value.map(scalarText).join(", ");
  if (value === null || value === void 0) return null;
  return scalarText(value);
}
function placeText(locator) {
  if (locator === null || locator === void 0) return null;
  if (typeof locator !== "object") return String(locator);
  const places = Object.entries(locator);
  if (!places.length) return null;
  if (places.some(([, place]) => place && typeof place === "object")) {
    if (places.length === 1 && ["value", "."].includes(places[0][0])) return placeText(places[0][1]);
    return places.map(([name, place]) => `${name}: ${placeText(place)}`).join("; ");
  }
  if (places.length === 1 && ["pointer", "value"].includes(places[0][0])) return String(places[0][1]);
  return places.map(([name, place]) => `${name} ${place}`).join(", ");
}
function captionTitle(caption) {
  const found = /^(.+?[.!?])(\s|$)/.exec(caption);
  return found ? found[1] : caption;
}
function figureName(figure) {
  if (!figure) return null;
  return Number.isInteger(figure.number) ? `Figure ${figure.number}` : figure.label || null;
}
function claimText(claim) {
  const figure = claim?.figure;
  if (figure?.label) {
    const name = figureName(figure);
    return figure.caption ? `${name} \u2014 ${captionTitle(figure.caption)}` : name;
  }
  return withoutTags(claim?.label) || claim?.claim_value || null;
}
function withoutTags(text2) {
  if (typeof text2 !== "string") return null;
  return text2.replace(/^\s*(?:\[[^\]\n]*\]\s*)+/, "").trim() || null;
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-overlays.js
function pickAnchor(claim) {
  return claim?.anchor ?? claim?.extras?.anchor ?? null;
}
var DOCUMENTS = ["manuscript", "supplementary"];
function anchorIn(claim, document2 = "manuscript") {
  if (document2 === "supplementary") {
    return claim?.supplementary_anchor ?? claim?.extras?.supplementary_anchor ?? null;
  }
  return document2 === "manuscript" ? pickAnchor(claim) : null;
}
function claimDocuments(claim) {
  return DOCUMENTS.filter((document2) => Number.isInteger(anchorIn(claim, document2)?.page));
}
function claimDocument(claim, preferred) {
  const documents = claimDocuments(claim);
  return documents.includes(preferred) ? preferred : documents[0] ?? null;
}
function claimPages(claim, document2) {
  const anchor = anchorIn(claim, document2);
  const places = [anchor, ...Array.isArray(anchor?.occurrences) ? anchor.occurrences : []];
  const pages = places.map((place) => place?.page).filter(Number.isInteger);
  return [...new Set(pages)].sort((a, b) => a - b);
}
function placementText(claim) {
  const names = { manuscript: "Main text", supplementary: "Supplementary" };
  const places = claimDocuments(claim).map((document2) => {
    const pages = claimPages(claim, document2);
    return t(
      pages.length > 1 ? "{document}, pages {n}" : "{document}, page {n}",
      { document: t(names[document2]), n: pages.join(", ") }
    );
  });
  return places.length ? places.join(t("; ")) : null;
}

// src/scitex_live_paper/_django/static/live_paper/js/present.js
var NEUTRAL = ["checking", "recorded", "unchecked"];
var GROUPS = /* @__PURE__ */ new Set(["verified", "suspect", "failed", "exception", "changed", ...NEUTRAL]);
var NAMES = {
  verified: "Verified",
  suspect: "Suspect",
  failed: "Failed",
  exception: "Exception",
  changed: "Changed since the record",
  checking: "Checking\u2026",
  recorded: "As of the record",
  unchecked: "Not checked"
};
var ICONS = {
  verified: "\u2713",
  suspect: "?",
  failed: "\u2717",
  exception: "\u2013",
  changed: "\u2717",
  checking: "\u2026",
  recorded: "\u25CB",
  unchecked: "\u25CB",
  step: ""
};
var files = null;
var states = /* @__PURE__ */ new Map();
var RECORDED = {
  state: "as_recorded",
  group: "recorded",
  files: [],
  say: {
    en: "As of the record: the files behind it were not read again.",
    ja: "\u8A18\u9332\u3057\u305F\u3068\u304D\u306E\u72B6\u614B\u3067\u3059\u3002\u6839\u62E0\u306E\u30D5\u30A1\u30A4\u30EB\u306F\u3001\u3044\u307E\u306F\u78BA\u8A8D\u3057\u3066\u3044\u307E\u305B\u3093\u3002"
  }
};
function startPresent(claims) {
  states = new Map((claims ?? []).map((claim) => [claim.claim_id, claim.present]));
}
function applyPresent(claims, status) {
  const answers = new Map((status?.claims ?? []).map((entry) => [entry.claim_id, entry]));
  files = status?.files ?? files ?? {};
  for (const claim of claims ?? []) {
    const answer = answers.get(claim.claim_id);
    if (answer?.present) claim.present = answer.present;
    else if (status || claim.present?.group === "checking") claim.present = { ...RECORDED, as_of: claim.present?.as_of };
  }
  startPresent(claims);
}
function presentGroup(claim) {
  const group = claim?.present?.group;
  return GROUPS.has(group) ? group : "recorded";
}
function groupOf(id) {
  return states.has(id) ? presentGroup({ present: states.get(id) }) : null;
}
function fileGroup(key) {
  if (files === null) return "checking";
  const state = key ? files[key]?.state : null;
  return { unchanged: "verified", changed: "changed", checking: "checking", not_checked: "unchecked" }[state] ?? "recorded";
}
function groupName(group, node) {
  return t(NAMES[group] ?? NAMES.recorded, {}, node);
}
function presentSentence(claim, node) {
  const say = claim?.present?.say ?? RECORDED.say;
  return say[readerLanguage(node)] ?? say.en ?? "";
}
function authorHint(node) {
  return t("For the authors: build the paper again with the present version, or add the files, and it can be checked.", {}, node);
}
function presentElement(claim, node) {
  const group = presentGroup(claim);
  const line = document.createElement("p");
  line.className = "lp-present";
  line.dataset.group = group;
  line.setAttribute("role", "status");
  const icon = document.createElement("span");
  icon.className = "lp-present-icon";
  icon.setAttribute("aria-hidden", "true");
  icon.textContent = ICONS[group];
  const words2 = document.createElement("span");
  const name = document.createElement("strong");
  name.textContent = groupName(group, node);
  if (!NEUTRAL.includes(group)) words2.append(name, " ");
  words2.append(presentSentence(claim, node));
  if ((group === "recorded" || group === "unchecked") && !claim?.present?.not_published) {
    const hint = document.createElement("small");
    hint.textContent = authorHint(node);
    words2.append(" ", hint);
  }
  const newer = claim?.present?.newer;
  if (newer) {
    const note2 = document.createElement("small");
    note2.className = "lp-present-newer";
    note2.textContent = newer[readerLanguage(node)] ?? newer.en;
    words2.append(" ", note2);
  }
  line.append(icon, words2);
  return line;
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-summary.js
var GROUPS2 = ["verified", "suspect", "failed", "exception"];
var BESIDE = ["changed", ...NEUTRAL];
function markMeaning(status) {
  if (status === "verified" || status === "frozen") return "verified";
  if (["mismatch", "missing", "failed"].includes(status)) return "failed";
  if (status === "exception") return "exception";
  return "suspect";
}
var KINDS = [
  ["sentence", "Sentences"],
  ["value", "Values"],
  ["statistic", "Statistics"],
  ["table", "Tables"],
  ["figure", "Figures"]
];
var KIND_NAMES = new Set(KINDS.map(([kind]) => kind));
function normalize(text2) {
  return String(text2 ?? "").normalize("NFKC").toLowerCase().trim();
}
function claimKind(claim) {
  const kind = normalize(claim?.claim_type);
  if (kind === "text") return "sentence";
  return KIND_NAMES.has(kind) ? kind : "other";
}
function summarizeClaims(claims) {
  const list = Array.isArray(claims) ? claims : [];
  const groups = Object.fromEntries(GROUPS2.map((group) => [group, 0]));
  const kinds = /* @__PURE__ */ new Map();
  for (const claim of list) {
    const group = presentGroup(claim);
    groups[group] = (groups[group] ?? 0) + 1;
    const kind = claimKind(claim);
    kinds.set(kind, (kinds.get(kind) ?? 0) + 1);
  }
  const named = KINDS.filter(([kind]) => kinds.has(kind)).map(([kind, label]) => [kind, label, kinds.get(kind)]);
  if (kinds.has("other")) named.push(["other", "Other", kinds.get("other")]);
  return { total: list.length, groups, kinds: named };
}
function kindStats(claims) {
  const list = Array.isArray(claims) ? claims : [];
  const all = { verified: 0, total: 0 };
  const kinds = {};
  for (const claim of list) {
    const kind = claimKind(claim);
    const entry = kinds[kind] ??= { verified: 0, total: 0 };
    const verified = presentGroup(claim) === "verified" ? 1 : 0;
    entry.total += 1;
    entry.verified += verified;
    all.total += 1;
    all.verified += verified;
  }
  return { all, kinds };
}
function el2(tag, className, text2) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text2 !== void 0) node.textContent = text2;
  return node;
}
function citationStats(citations) {
  const items = Array.isArray(citations?.items) ? citations.items : [];
  return {
    verified: items.filter((item) => item?.status === "verified").length,
    total: items.length
  };
}
function plural(count, word2) {
  return t(count === 1 ? `{n} ${word2}` : `{n} ${word2}s`, { n: count });
}
function totalsText(claimCount, citationCount) {
  const parts = [plural(claimCount, "claim")];
  if (citationCount) parts.push(plural(citationCount, "citation"));
  return parts.join(" \xB7 ");
}
var KEY = {
  verified: "Verified: matches its source",
  suspect: "Suspect: not confirmed yet (registered, or no registered source)",
  failed: "Failed: mismatch with, or missing, its source",
  exception: "Exception: declared outside the auto-verification chain"
};
function claimSummaryElement(claims, legend, citations) {
  const summary = summarizeClaims(claims);
  const citationCount = citationStats(citations).total;
  if (!summary.total && !citationCount) return null;
  const box = el2("div", "lp-claim-summary");
  const totals = el2("p", "lp-claim-summary-totals", totalsText(summary.total, citationCount));
  totals.dataset.claims = String(summary.total);
  totals.dataset.citations = String(citationCount);
  if (citations?.summary) totals.title = citations.summary;
  if (!summary.total) {
    box.append(totals);
    return box;
  }
  const states2 = el2("p", "lp-claim-summary-states");
  states2.setAttribute("role", "group");
  states2.setAttribute("aria-label", t("Claims by status"));
  const statuses = Array.isArray(legend?.statuses) ? legend.statuses : [];
  for (const group of [...GROUPS2, ...BESIDE.filter((name) => summary.groups[name])]) {
    const count = summary.groups[group];
    const chip = el2("span", "lp-claim-summary-state");
    chip.dataset.group = group;
    chip.dataset.count = String(count);
    const meaning = readerLanguage() === "ja" ? KEY[group] && t(KEY[group]) : statuses.find((entry) => entry?.status === group)?.meaning;
    if (typeof meaning === "string" && meaning) chip.title = meaning;
    const swatch = el2("span", "lp-claim-legend-swatch");
    swatch.setAttribute("aria-hidden", "true");
    const name = groupName(group);
    chip.append(swatch, el2("span", null, `${name} (${count}/${summary.total})`));
    states2.append(chip);
  }
  const kinds = el2("p", "lp-claim-summary-kinds");
  kinds.setAttribute("role", "group");
  kinds.setAttribute("aria-label", t("Claims by kind"));
  summary.kinds.forEach(([kind, label, count], index) => {
    if (index) kinds.append(" \xB7 ");
    const item = el2("span", "lp-claim-summary-kind", `${t(label)} ${count}`);
    item.dataset.kind = kind;
    item.dataset.count = String(count);
    kinds.append(item);
  });
  box.append(totals, states2, kinds);
  return box;
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-marks.js
function toOverlay(claim, document2 = "manuscript") {
  const anchor = anchorIn(claim, document2);
  if (!Number.isInteger(anchor?.page) || anchor.page < 1 || !Array.isArray(anchor.bbox) || anchor.bbox.length !== 4 || !anchor.bbox.every(Number.isFinite)) return null;
  const figure = claim.claim_type === "figure" || claim.figure_id || claim.extras?.figure_id;
  const present2 = presentGroup(claim);
  const group = NEUTRAL.includes(present2) ? "neutral" : present2;
  const sentence = group === "verified" && claimKind(claim) === "sentence";
  return {
    id: claim.claim_id,
    document: document2,
    page: anchor.page,
    bbox: figure ? barBox(anchor) : anchor.bbox,
    appearance: figure ? "region" : "highlight",
    label: t("Trace evidence for {claim} ({state})", {
      claim: claimText(claim) ?? claim.claim_id,
      state: sentence ? t("evidence verified") : groupName(present2)
    }),
    status: sentence ? "sentence" : group === markMeaning(claim.status) ? claim.status : group,
    readonly: claim.readonly === true || claim.extras?.locked === true,
    target: { figureId: claim.figure_id ?? claim.extras?.figure_id ?? null }
  };
}
function toOverlays(claim, document2 = "manuscript") {
  const first = toOverlay(claim, document2);
  if (!first) return [];
  const anchor = anchorIn(claim, document2);
  const figure = first.appearance === "region";
  const seen = /* @__PURE__ */ new Set([first.page + ":" + first.bbox.join(",")]);
  const overlays = [first];
  for (const place of Array.isArray(anchor.occurrences) ? anchor.occurrences : []) {
    if (!Number.isInteger(place?.page) || place.page < 1 || !Array.isArray(place.bbox) || place.bbox.length !== 4 || !place.bbox.every(Number.isFinite)) continue;
    const bbox = figure ? barBox({ ...anchor, bbox: place.bbox }) : place.bbox;
    const key = place.page + ":" + bbox.join(",");
    if (seen.has(key)) continue;
    seen.add(key);
    overlays.push({ ...first, page: place.page, bbox });
  }
  return overlays;
}
var BAR_GAP_PT = 4;
function barBox(anchor) {
  const [x0, y0, x1, y1] = anchor.bbox;
  const bar = Number.isFinite(anchor.bar_x) ? Math.min(anchor.bar_x, x0) : x0 - BAR_GAP_PT;
  return [bar, y0, x1, y1];
}
function toComment(comment) {
  const { claim_id, ...region } = comment.target || {};
  return {
    id: comment.id,
    body: comment.body,
    author: comment.author,
    target: claim_id ? { overlayId: claim_id } : region
  };
}
function commentIn(comment, document2) {
  const target = comment.target || {};
  return Boolean(target.claim_id) || (target.document ?? "manuscript") === document2;
}

// src/scitex_live_paper/_django/static/live_paper/js/press-areas.js
var MARKS = '.lp-rich-overlay[data-appearance="highlight"], [data-stx-pdf-layer="links"] > a[data-citation-key]';
var OVERLAYS = ".lp-rich-overlays";
var REACH = 8;
function roomBetween(boxes, reach = REACH) {
  const room = boxes.map(() => ({ top: Infinity, right: Infinity, bottom: Infinity, left: Infinity }));
  const middle = (box, start, end) => (box[start] + box[end]) / 2;
  const follows = (a, b, start, end) => middle(b, start, end) > a[end] && middle(a, start, end) < b[start];
  const share = (space) => Math.max(0, space / 2);
  boxes.forEach((a, i) => boxes.forEach((b, j) => {
    if (i === j) return;
    const below = b.top - a.bottom;
    const beside = b.left - a.right;
    if (below < 2 * reach && follows(a, b, "top", "bottom") && a.left - reach < b.right + reach && b.left - reach < a.right + reach) {
      room[i].bottom = Math.min(room[i].bottom, share(below));
      room[j].top = Math.min(room[j].top, share(below));
    } else if (beside < 2 * reach && follows(a, b, "left", "right") && a.top < b.bottom && b.top < a.bottom) {
      room[i].right = Math.min(room[i].right, share(beside));
      room[j].left = Math.min(room[j].left, share(beside));
    }
  }));
  return room;
}
function depths(boxes) {
  const area = (box) => (box.right - box.left) * (box.bottom - box.top);
  const deep = boxes.map(() => 0);
  const largestFirst = boxes.map((_, i) => i).sort((i, j) => area(boxes[j]) - area(boxes[i]));
  largestFirst.forEach((i, at) => {
    const [x, y] = [(boxes[i].left + boxes[i].right) / 2, (boxes[i].top + boxes[i].bottom) / 2];
    for (const j of largestFirst.slice(0, at)) {
      const b = boxes[j];
      if (area(b) > area(boxes[i]) && b.left < x && x < b.right && b.top < y && y < b.bottom) {
        deep[i] = Math.max(deep[i], deep[j] + 1);
      }
    }
  });
  return deep;
}
function fit(page) {
  const marks = [...page.querySelectorAll(MARKS)];
  const boxes = marks.map((mark) => mark.getBoundingClientRect());
  const room = roomBetween(boxes);
  const depth = depths(boxes);
  marks.forEach((mark, i) => {
    mark.style.zIndex = depth[i] || "";
    for (const [side, space] of Object.entries(room[i])) {
      if (space < REACH) mark.style.setProperty(`--lp-room-${side}`, `${space}px`);
      else mark.style.removeProperty(`--lp-room-${side}`);
    }
  });
}
function bindPressAreas(container, pageSelector) {
  const waiting = /* @__PURE__ */ new Set();
  const observer = new MutationObserver((records) => {
    for (const record of records) {
      const drawn = record.type === "attributes" || [...record.addedNodes].some((node) => node instanceof Element && node.matches(OVERLAYS));
      const page = drawn && record.target.closest(pageSelector);
      if (!page) continue;
      if (!waiting.size) {
        requestAnimationFrame(() => {
          const pages = [...waiting];
          waiting.clear();
          pages.forEach(fit);
        });
      }
      waiting.add(page);
    }
  });
  observer.observe(container, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-citation-key"] });
  return () => observer.disconnect();
}

// src/scitex_live_paper/_django/static/live_paper/js/bibliography-highlights.js
function createBibliographyHighlights(citations = {}, onSelect) {
  const pages = /* @__PURE__ */ new Map();
  let references = /* @__PURE__ */ new Map();
  let activeDocument;
  function select(key, goToReference) {
    onSelect?.(key, Object.hasOwn(citations, key) ? citations[key] : { status: "unknown" }, goToReference);
  }
  function mark(node, key) {
    node.dataset.citationKey = key;
    node.dataset.status = Object.hasOwn(citations, key) ? citations[key].status : "unknown";
    node.title = key + " \xB7 " + t(node.dataset.status);
  }
  return {
    documentLoaded(pdf) {
      activeDocument = pdf;
      pages.clear();
      references = /* @__PURE__ */ new Map();
      void pdf.getDestinations().then(async (destinations) => {
        const resolved = /* @__PURE__ */ new Map();
        for (const [name, dest] of Object.entries(destinations ?? {})) {
          if (!name.startsWith("cite.") || !Array.isArray(dest)) continue;
          const [ref, mode, left, top] = dest;
          if (mode?.name !== "XYZ" || !Number.isFinite(left) || !Number.isFinite(top)) continue;
          const index = Number.isInteger(ref) ? ref : await pdf.getPageIndex(ref).catch(() => -1);
          if (index < 0 || index >= pdf.numPages) continue;
          const page = resolved.get(index + 1) ?? [];
          page.push({ left, top, key: name.slice(5) });
          resolved.set(index + 1, page);
        }
        if (pdf !== activeDocument) return;
        references = resolved;
        for (const [page, surface] of pages) markReferences(surface, references.get(page), mark, select);
      }).catch((error) => console.warn("[pdf-viewer] bibliography destinations unavailable", error));
    },
    pageRendered(page, surface) {
      pages.set(page, surface);
      markReferences(surface, references.get(page), mark, select);
      const pdf = activeDocument;
      if (!surface.element.querySelector('[data-stx-pdf-layer="links"]') || !pdf) return;
      void pdf.getPage(page).then((proxy) => proxy.getAnnotations({ intent: "display" })).then((annotations) => {
        if (pdf === activeDocument && pages.get(page) === surface) {
          markCitationLinks(surface, annotations, mark, select);
        }
      }).catch((error) => console.warn("[pdf-viewer] citation links unavailable", error));
    }
  };
}
function markReferences(surface, references, mark, select) {
  if (!references?.length) return;
  const origin = surface.element.getBoundingClientRect();
  const spans = [...surface.element.querySelectorAll('[data-stx-pdf-layer="text"] span')].filter((span) => !span.childElementCount && span.textContent.trim()).map((span) => ({ span, bounds: span.getBoundingClientRect() }));
  for (const reference of references) {
    const [x, y] = surface.pdfToViewportPoint(reference.left, reference.top);
    const start = spans.find(
      ({ bounds }) => Math.abs(bounds.left - origin.x - x) < bounds.height * 0.7 && Math.abs(bounds.top - origin.y - y) < bounds.height * 0.65
    );
    if (!start) continue;
    for (const { span, bounds } of spans) {
      if (bounds.left >= start.bounds.left - 1 && Math.abs(bounds.top - start.bounds.top) < start.bounds.height * 0.45) {
        span.classList.add("lp-bibliography-highlight");
        mark(span, reference.key);
        if (span === start.span) {
          span.setAttribute("role", "button");
          span.setAttribute("aria-label", t("Inspect reference {key} ({state})", { key: reference.key, state: t(span.dataset.status) }));
          span.tabIndex = 0;
          span.onkeydown = (event) => {
            if (event.key !== "Enter" && event.key !== " ") return;
            event.preventDefault();
            select(reference.key);
          };
        }
        span.onclick = () => {
          if (window.getSelection()?.isCollapsed !== false) select(reference.key);
        };
      }
    }
  }
}
function markCitationLinks(surface, annotations, mark, select) {
  const links = [...surface.element.querySelectorAll('[data-stx-pdf-layer="links"] > a')];
  for (const annotation of annotations) {
    let inspect = function(event) {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      select(key, () => {
        link2.removeEventListener("click", inspect, true);
        link2.click();
        link2.addEventListener("click", inspect, true);
      });
    };
    if (annotation.subtype !== "Link" || typeof annotation.dest !== "string" || !annotation.dest.startsWith("cite.") || !Array.isArray(annotation.rect)) continue;
    const [x0, y0, x1, y1] = surface.pdfToViewportRect(annotation.rect);
    const rect = [Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0)];
    const link2 = links.find((item) => !item.dataset.citationKey && ["left", "top", "width", "height"].every((prop, index) => Math.abs(parseFloat(item.style[prop]) - rect[index]) < 0.5));
    if (!link2) continue;
    const key = annotation.dest.slice(5);
    mark(link2, key);
    link2.setAttribute("aria-label", t("Inspect citation {key} ({state})", { key, state: t(link2.dataset.status) }));
    link2.addEventListener("click", inspect, true);
  }
}

// src/scitex_live_paper/_django/static/live_paper/js/request-errors.js
var MESSAGES = {
  en: {
    tooLargeSized: (limit, size) => `This paper's evidence data is too large to show (limit ${limit}, this file ${size}).`,
    tooLargeLimit: (limit) => `This paper's evidence data is too large to show (limit ${limit}).`,
    tooLarge: () => "This paper's evidence data is too large to show.",
    busy: () => "The server is busy. Try again in a moment.",
    failed: () => "This could not be loaded.",
    retry: () => "Try again"
  },
  ja: {
    tooLargeSized: (limit, size) => `\u3053\u306E\u8AD6\u6587\u306E\u6839\u62E0\u30C7\u30FC\u30BF\u304C\u5927\u304D\u3059\u304E\u3066\u8868\u793A\u3067\u304D\u307E\u305B\u3093\uFF08\u4E0A\u9650 ${limit}\u3001\u3053\u306E\u30D5\u30A1\u30A4\u30EB ${size}\uFF09`,
    tooLargeLimit: (limit) => `\u3053\u306E\u8AD6\u6587\u306E\u6839\u62E0\u30C7\u30FC\u30BF\u304C\u5927\u304D\u3059\u304E\u3066\u8868\u793A\u3067\u304D\u307E\u305B\u3093\uFF08\u4E0A\u9650 ${limit}\uFF09`,
    tooLarge: () => "\u3053\u306E\u8AD6\u6587\u306E\u6839\u62E0\u30C7\u30FC\u30BF\u304C\u5927\u304D\u3059\u304E\u3066\u8868\u793A\u3067\u304D\u307E\u305B\u3093",
    busy: () => "\u30B5\u30FC\u30D0\u30FC\u304C\u6DF7\u307F\u5408\u3063\u3066\u3044\u307E\u3059\u3002\u5C11\u3057\u5F85\u3063\u3066\u304B\u3089\u518D\u8A66\u884C\u3057\u3066\u304F\u3060\u3055\u3044\u3002",
    failed: () => "\u8AAD\u307F\u8FBC\u3081\u307E\u305B\u3093\u3067\u3057\u305F\u3002",
    retry: () => "\u518D\u8A66\u884C"
  }
};
function language(node) {
  const lang = node?.closest?.("[lang]")?.getAttribute("lang") || document.documentElement.lang || navigator.language || "en";
  return lang.toLowerCase().startsWith("ja") ? "ja" : "en";
}
function text(node) {
  return MESSAGES[language(node ?? document.getElementById("live-paper-root"))];
}
function retryLabel(node) {
  return text(node).retry();
}
function formatBytes(bytes) {
  if (bytes >= 1024 * 1024) return `${Math.round(bytes / (1024 * 1024))} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} kB`;
  return `${bytes} bytes`;
}
function tooLargeMessage(body, node) {
  if (body?.code !== "too_large") return null;
  const words2 = text(node);
  const limit = Number.isFinite(body.limit_bytes) ? formatBytes(body.limit_bytes) : null;
  const size = Number.isFinite(body.size_bytes) ? formatBytes(body.size_bytes) : null;
  if (limit && size) return words2.tooLargeSized(limit, size);
  if (limit) return words2.tooLargeLimit(limit);
  return words2.tooLarge();
}
async function requestError(response, node) {
  const raw = await response.text().catch(() => "");
  let body = null;
  try {
    body = raw ? JSON.parse(raw) : null;
  } catch {
  }
  return failure(response.status, body, node);
}
function failure(status, body, node) {
  const words2 = text(node);
  const limit = tooLargeMessage(body, node);
  let message;
  let retry = false;
  if (limit) {
    message = limit;
  } else if (status === 413) {
    message = words2.tooLarge();
  } else if (!body && [502, 503, 504].includes(status)) {
    message = words2.busy();
    retry = true;
  } else if (typeof body?.error === "string" && body.error) {
    message = t(body.error, {}, node ?? document.getElementById("live-paper-root"));
    retry = status >= 500;
  } else {
    message = words2.failed();
    retry = status >= 500 || status === 0;
  }
  const error = new Error(message);
  error.status = status;
  error.retry = retry;
  error.body = body;
  return error;
}
function showRequestError(container, error, retry, className = "lp-request-error") {
  const line = document.createElement("p");
  line.className = className;
  line.setAttribute("role", "status");
  line.textContent = error?.message || text(container).failed();
  if (error?.retry && typeof retry === "function") {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "stx-button lp-request-retry";
    button.textContent = text(container).retry();
    button.addEventListener("click", retry, { once: true });
    line.append(" ", button);
  }
  container.replaceChildren(line);
  return line;
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-coverage.js
var KIND = { number: "Number", figure: "Figure", table: "Table", reference: "Citation" };
var DOCUMENT = { manuscript: "Main", supplementary: "Supplementary" };
async function showClaimCoverage(apiBase, viewer, status, { locate } = {}) {
  if (!status) return;
  status.hidden = false;
  status.textContent = t("Checking for unregistered claims\u2026");
  const root2 = status.closest("#live-paper-root");
  const showMarks = (shown) => {
    if (root2) root2.toggleAttribute("data-coverage-shown", shown);
  };
  try {
    const response = await fetch(withBundleContext(apiBase + "claim-coverage"), {
      credentials: "same-origin"
    });
    if (response.status === 503) {
      showRequestError(
        status,
        await requestError(response, status),
        () => showClaimCoverage(apiBase, viewer, status, { locate })
      );
      return;
    }
    if (!response.ok) throw new Error("Coverage request failed");
    const { findings, state } = await response.json();
    if (!Array.isArray(findings) || !["complete", "partial"].includes(state)) {
      throw new Error("Coverage scan unavailable");
    }
    viewer.setCoverage(findings);
    const scope = t(state === "partial" ? "Partial coverage check" : "Coverage check");
    if (!findings.length) {
      status.textContent = t("{scope} \xB7 No unregistered items found (numbers written as words are not checked)", { scope });
      return;
    }
    const details = document.createElement("details");
    details.className = "lp-coverage-findings";
    details.addEventListener("toggle", () => showMarks(details.open));
    const summary = document.createElement("summary");
    summary.textContent = t(
      findings.length === 1 ? "{scope} \xB7 {n} unregistered item to review (dashed amber marks)" : "{scope} \xB7 {n} unregistered items to review (dashed amber marks)",
      { scope, n: findings.length }
    );
    const list = document.createElement("ol");
    for (const finding of findings) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      const where = DOCUMENT[finding.document] ? `${t(DOCUMENT[finding.document])} p. ` : "p. ";
      const kind = t(KIND[finding.kind] ?? "Item");
      button.textContent = `${where}${finding.page} \xB7 ${kind} ${finding.label ?? ""}`.trim();
      if (finding.document) button.dataset.document = finding.document;
      const target = {
        page: finding.page,
        bbox: finding.bbox,
        ...finding.document ? { document: finding.document } : {}
      };
      button.addEventListener("click", () => {
        showMarks(true);
        (locate ?? ((f) => viewer.goTo?.(f) ?? viewer.navigation?.goTo(f)))(target);
      });
      item.append(button);
      list.append(item);
    }
    details.append(summary, list);
    status.replaceChildren(details);
  } catch {
    status.textContent = t("Coverage check unavailable");
  }
}
function paintClaimCoverage(surface, findings = []) {
  surface.element.querySelector(":scope > .lp-coverage-layer")?.remove();
  if (!findings.length) return;
  const layer = document.createElement("div");
  layer.className = "lp-coverage-layer";
  layer.setAttribute("aria-hidden", "true");
  for (const { bbox, kind } of findings) {
    const [x0, y0, x1, y1] = surface.pdfToViewportRect(bbox);
    const marker = document.createElement("span");
    marker.className = "lp-coverage-mark";
    marker.dataset.kind = kind;
    Object.assign(marker.style, {
      left: `${Math.min(x0, x1)}px`,
      top: `${Math.min(y0, y1)}px`,
      width: `${Math.abs(x1 - x0)}px`,
      height: `${Math.abs(y1 - y0)}px`
    });
    layer.append(marker);
  }
  surface.element.append(layer);
}

// src/scitex_live_paper/_django/static/live_paper/js/shared-words.js
var LABELS = [
  ".rpdf-nav-titlebar > *",
  ".rpdf-nav-controls > button",
  ".rpdf-nav-content > div",
  ".rpdf-nav-pages button",
  ".rpdf-discussion > h3",
  ".rpdf-discussion > p",
  ".rpdf-discussion form > label",
  ".rpdf-discussion form > button",
  ".rpdf-discussion form > p"
].join(", ");
var PAGE = /^Page (\d+)$/;
var ATTRIBUTES = ["title", "aria-label"];
function word(text2) {
  const page = PAGE.exec(text2.trim());
  return page ? t("Page {n}", { n: page[1] }) : t(text2);
}
function translate(scope) {
  for (const node of [scope, ...scope.querySelectorAll(LABELS + ", .rpdf-discussion")]) {
    for (const name of ATTRIBUTES) {
      const text2 = node.getAttribute(name);
      if (text2 && word(text2) !== text2) node.setAttribute(name, word(text2));
    }
    if (!node.matches(LABELS)) continue;
    for (const child of node.childNodes) {
      if (child.nodeType !== Node.TEXT_NODE) continue;
      if (word(child.data) !== child.data) child.data = word(child.data);
    }
  }
}
function followWords(scope) {
  if (!scope || scope.dataset.lpWords || readerLanguage(scope) !== "ja") return;
  scope.dataset.lpWords = "ja";
  translate(scope);
  new MutationObserver(() => translate(scope)).observe(scope, {
    childList: true,
    characterData: true,
    subtree: true,
    attributes: true,
    attributeFilter: ATTRIBUTES
  });
}

// src/scitex_live_paper/_django/static/live_paper/js/local-time.js
var MOMENT = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/;
var two = (n) => String(n).padStart(2, "0");
function localMoment2(iso) {
  if (typeof iso !== "string" || !MOMENT.test(iso)) return null;
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) return null;
  const day = `${at.getFullYear()}-${two(at.getMonth() + 1)}-${two(at.getDate())}`;
  return { day, stamp: `${day} ${two(at.getHours())}:${two(at.getMinutes())}` };
}
function localStamp(iso) {
  return localMoment2(iso)?.stamp ?? String(iso ?? "");
}
function localClock(iso, node) {
  const lang = readerLanguage(node);
  const own = globalThis.navigator?.language?.toLowerCase().startsWith(lang);
  return new Date(iso).toLocaleTimeString(own ? [] : lang, { hour: "2-digit", minute: "2-digit" });
}
function inLocalTime(sentence, iso) {
  const local = localMoment2(iso);
  if (!local) return sentence;
  const [, day, clock] = MOMENT.exec(iso);
  return sentence.replace(new RegExp(`${day}( ${clock})?`, "g"), (_found, time) => time ? local.stamp : local.day);
}
function showLocalDays(scope) {
  const localDay2 = (text2, at) => {
    const place = text2.lastIndexOf(at.slice(0, 10));
    const local = localMoment2(at);
    return local && place >= 0 ? text2.slice(0, place) + local.day + text2.slice(place + 10) : text2;
  };
  const marked = [...scope.querySelectorAll("[data-lp-at], .lp-stage-versions time[datetime]")];
  for (const element2 of marked) {
    const line = [...element2.childNodes].findLast((node) => node.nodeType === 3 && node.data.trim());
    if (line) line.data = localDay2(line.data, element2.dataset.lpAt ?? element2.dateTime);
  }
  const version = marked.find((element2) => element2.matches("[data-lp-paper-version]"));
  if (version && scope.title) scope.title = localDay2(scope.title, version.dataset.lpAt);
}
function followTimes(scope) {
  if (!scope || scope.dataset.lpTimes) return;
  scope.dataset.lpTimes = "local";
  const rewrite = () => {
    for (const time of scope.querySelectorAll("time[datetime]")) {
      const shown = time.textContent.replace(/\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC$/, localStamp(time.dateTime));
      if (shown !== time.textContent) time.textContent = shown;
    }
  };
  rewrite();
  new MutationObserver(rewrite).observe(scope, { childList: true, subtree: true });
}

// src/scitex_live_paper/_django/static/live_paper/js/comments.js
function el3(tag, className, text2) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text2 !== void 0 && text2 !== null) node.textContent = text2;
  return node;
}
async function fetchComments(apiBase) {
  const res = await fetch(withBundleContext(apiBase + "comments"), {
    headers: { Accept: "application/json" }
  });
  if (!res.ok) throw new Error("Comments unavailable");
  const body = await res.json();
  return Array.isArray(body.comments) ? body.comments : [];
}
async function postComment(apiBase, { body, target, author, kind }) {
  const comment = { body, target };
  if (author) comment.author = author;
  if (kind) comment.kind = kind;
  const token = document.querySelector('meta[name="live-paper-csrf-token"]')?.content;
  if (!token || token === "NOTPROVIDED") throw new Error("LivePaper CSRF token missing; reload the viewer");
  const res = await fetch(withBundleContext(apiBase + "comments"), {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRFToken": token },
    body: JSON.stringify({ comment })
  });
  const payload = await res.json().catch(() => ({}));
  if (!res.ok || !payload.comment) {
    throw new Error(payload.error || `comment post failed: ${res.status}`);
  }
  return payload.comment;
}
function showComments(panel, { apiBase, page, note: note2, claimId, onComments, document: shown }) {
  const targetControl = el3("label", null, t("Attach to"));
  const select = el3("select", "stx-select");
  const onSupplement = shown === "supplementary";
  const pageName = (n, supplement) => t(supplement ? "Supplementary page {n}" : "PDF page {n}", { n });
  if (note2) select.add(new Option(`${pageName(page, onSupplement)} \xB7 ${t("note location")}`, "note"));
  if (page) select.add(new Option(pageName(page, onSupplement), "page"));
  if (claimId) select.add(new Option(`${t("Claim")} \xB7 ${claimId}`, "claim"));
  targetControl.append(select);
  let comments = [];
  function toDiscussion(comment) {
    const { created_at, target, ...rest } = comment;
    return {
      ...rest,
      createdAt: created_at,
      target: target.claim_id ? { overlayId: target.claim_id } : target
    };
  }
  panel.replaceChildren();
  followWords(panel);
  followTimes(panel);
  return renderPdfDiscussion(panel, {
    load: async () => {
      comments = await fetchComments(apiBase);
      onComments(comments);
      return comments.map(toDiscussion);
    },
    post: select.options.length ? async (body) => {
      const target = select.value === "claim" ? { claim_id: claimId } : select.value === "note" ? note2 : { page, ...onSupplement ? { document: shown } : {} };
      const entry = await postComment(apiBase, { body, target });
      comments.push(entry);
      onComments(comments);
      return toDiscussion(entry);
    } : void 0,
    targetControl,
    labelTarget: (target) => {
      if (target.overlayId) return `${t("Claim")} \xB7 ${target.overlayId}`;
      if (target.page) {
        return pageName(target.page, target.document === "supplementary") + (target.bbox ? " \xB7 " + t("note location") : "");
      }
      return t("Quoted passage");
    }
  });
}

// src/scitex_live_paper/_django/static/live_paper/js/host-links.js
function hostUrl(url) {
  if (typeof url !== "string" || !url.startsWith("/") || url.startsWith("//") || url.includes("\\")) {
    return null;
  }
  return url;
}
function provenanceUrl(href) {
  const local = hostUrl(href);
  if (local) return local;
  if (typeof href !== "string" || !/^https?:\/\//i.test(href)) return null;
  try {
    return new URL(href).href;
  } catch {
    return null;
  }
}
function fileNameElement(doc, path, links) {
  const node = filePathElement(doc, path, links);
  const code = node.matches("code") ? node : node.querySelector("code");
  const name = String(path).split("/").filter(Boolean).pop() || String(path);
  if (code) code.textContent = name;
  node.title = String(path);
  return node;
}
function filePathElement(doc, path, links) {
  const code = doc.createElement("code");
  code.textContent = String(path);
  const url = hostUrl(links?.file);
  if (!url) return code;
  const anchor = doc.createElement("a");
  anchor.className = "lp-host-file-link";
  anchor.href = url;
  anchor.target = "_blank";
  anchor.rel = "noopener";
  anchor.title = "Open in the project browser";
  anchor.append(code);
  return anchor;
}

// src/scitex_live_paper/_django/static/live_paper/js/port-events.js
function bindPortEvents(rootEl, apiBase) {
  rootEl.addEventListener("click", (event) => {
    const hit = event.target.closest("[data-lp-port]");
    if (!hit || !rootEl.contains(hit)) return;
    const port = hit.getAttribute("data-lp-port");
    const target = hit.getAttribute("data-lp-target");
    if (!port || !target) return;
    rootEl.dispatchEvent(
      new CustomEvent("live-paper:evidence-request", {
        bubbles: true,
        detail: { port, target }
      })
    );
  });
  rootEl.addEventListener("live-paper:evidence-request", (event) => {
    const { port, target } = event.detail || {};
    if (!port || !target) return;
    fetchPortFragment(apiBase, port, target).then((body) => {
      rootEl.dispatchEvent(
        new CustomEvent("live-paper:evidence-response", {
          bubbles: true,
          detail: { port, target, fragment: body }
        })
      );
      renderEvidencePopup(rootEl, body);
    }).catch((err) => {
      renderEvidencePopup(rootEl, {
        title: port + ":" + target,
        html: '<p class="lp-evidence-error">' + escapeHtml(err?.message || t("Evidence unavailable.")) + "</p>",
        provenance: [],
        _error: String(err)
      });
    });
  });
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}
async function fetchPortFragment(apiBase, port, target, { signal } = {}) {
  const url = apiBase + "port/" + encodeURIComponent(port) + "/" + encodeURIComponent(target);
  const response = await fetch(withBundleContext(url), { headers: { Accept: "application/json" }, signal });
  if (!response.ok) throw await requestError(response, document.getElementById("live-paper-root"));
  return response.json();
}
function renderEvidencePopup(rootEl, fragment) {
  closeEvidencePopup(rootEl);
  const popup = document.createElement("div");
  popup.className = "lp-evidence-popup";
  popup.setAttribute("role", "dialog");
  const title = document.createElement("div");
  title.className = "lp-evidence-title";
  title.textContent = fragment.title || t("Evidence");
  popup.appendChild(title);
  appendFragment(popup, fragment);
  if (fragment.recipe_path && rootEl.dataset.openWithUrl && rootEl.dataset.viewProject) {
    addRecipeLinks(rootEl, popup, fragment.recipe_path);
  }
  const close = document.createElement("button");
  close.className = "lp-evidence-close";
  close.type = "button";
  close.textContent = t("Close");
  close.addEventListener("click", () => closeEvidencePopup(rootEl));
  popup.appendChild(close);
  rootEl.appendChild(popup);
  return popup;
}
function appendFragment(container, fragment) {
  const body = document.createElement("div");
  body.className = "lp-evidence-body";
  body.innerHTML = fragment.html || "";
  container.appendChild(body);
  const provenance = Array.isArray(fragment.provenance) ? fragment.provenance : [];
  if (provenance.length > 0) {
    const list = document.createElement("ul");
    list.className = "lp-evidence-provenance";
    for (const link2 of provenance) {
      const item = document.createElement("li");
      const url = provenanceUrl(link2.href);
      const entry = document.createElement(url ? "a" : "span");
      if (url) {
        entry.href = url;
        entry.target = "_blank";
        entry.rel = "noopener";
      }
      entry.textContent = link2.label || link2.href || "(provenance)";
      item.appendChild(entry);
      list.appendChild(item);
    }
    container.appendChild(list);
  } else {
    const note2 = document.createElement("p");
    note2.className = "lp-evidence-no-provenance";
    note2.textContent = fragment._error || t("No provenance links.");
    container.appendChild(note2);
  }
  return body;
}
async function addRecipeLinks(rootEl, popup, path) {
  const url = new URL(rootEl.dataset.openWithUrl, window.location.origin);
  if (url.origin !== window.location.origin) return;
  url.searchParams.set("project", rootEl.dataset.viewProject);
  url.searchParams.set("path", path);
  const actions = document.createElement("ul");
  actions.className = "lp-evidence-provenance";
  actions.setAttribute("aria-label", t("Source recipe"));
  actions.hidden = true;
  popup.appendChild(actions);
  try {
    const response = await fetch(url, { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error("Recipe lookup failed");
    const { data: entries } = await response.json();
    for (const entry of entries) {
      const destination = new URL(entry.url, window.location.origin);
      if (destination.origin !== window.location.origin) continue;
      const item = document.createElement("li");
      const link2 = document.createElement("a");
      link2.href = destination.href;
      link2.textContent = t("Open recipe in {app}", { app: entry.label });
      item.appendChild(link2);
      actions.appendChild(item);
    }
  } catch {
  }
  if (!actions.childElementCount) {
    const item = document.createElement("li");
    item.textContent = t("Source recipe unavailable.");
    actions.appendChild(item);
  }
  actions.hidden = false;
}
function closeEvidencePopup(rootEl) {
  const open = rootEl.querySelector(":scope > .lp-evidence-popup");
  if (open) open.remove();
}

// src/scitex_live_paper/_django/static/live_paper/js/statistics-preview.js
var MISSING = "\u2014";
function element(tag, text2) {
  const node = document.createElement(tag);
  if (text2 !== void 0) node.textContent = text2;
  return node;
}
function number(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return MISSING;
  return value !== 0 && Math.abs(value) < 1e-3 ? value.toExponential(3) : Number(value.toPrecision(5)).toString();
}
function effect(row) {
  if (typeof row.effect_size !== "number") return MISSING;
  const result = [row.effect_size_metric, number(row.effect_size)].filter(Boolean).join(" ");
  const interval = Array.isArray(row.effect_ci) ? row.effect_ci.map(number).join(" \u2013 ") : "";
  return interval ? result + " [" + interval + "]" : result;
}
function resultTable(rows) {
  const wrap = element("div");
  wrap.className = "lp-stats-table-scroll";
  const table = element("table");
  const header = table.createTHead().insertRow();
  const hasInterval = rows.some((row) => Array.isArray(row?.ci));
  const headers = ["Test", "Role", "Statistic", "df", "p", "Effect size"];
  if (hasInterval) headers.push("Confidence interval");
  for (const label of headers) {
    const heading = element("th", label);
    heading.scope = "col";
    header.append(heading);
  }
  const body = table.createTBody();
  for (const row of rows) {
    if (!row || typeof row !== "object") continue;
    const values2 = [
      row.method || row.label || row.test_method || row.test || MISSING,
      typeof row.role === "string" && row.role ? row.role[0].toUpperCase() + row.role.slice(1) : MISSING,
      number(row.statistic),
      Array.isArray(row.df) ? row.df.map(number).join(", ") : number(row.df),
      number(row.p_value ?? row.pvalue),
      effect(row)
    ];
    if (hasInterval) values2.push(Array.isArray(row.ci) ? row.ci.map(number).join(" \u2013 ") : MISSING);
    const tr = body.insertRow();
    for (const value of values2) tr.insertCell().textContent = value;
  }
  wrap.append(table);
  return wrap;
}
function appendApa(node, segments, plain) {
  if (!Array.isArray(segments) || !segments.length) {
    node.textContent = plain;
    return;
  }
  for (const segment of segments) {
    if (typeof segment?.text !== "string") continue;
    const tag = { sym: "i", sup: "sup", sub: "sub" }[segment.kind];
    node.append(tag ? element(tag, segment.text) : segment.text);
  }
}
function detailedResult(row, open) {
  const rows = row.apa_table ?? row.apa?.table;
  if (!Array.isArray(rows) || !rows.length) return null;
  const detail = element("details");
  detail.open = open;
  detail.append(element("summary", row.method || row.label || row.test_method || row.test));
  const table = element("table");
  const body = table.createTBody();
  for (const row2 of rows) {
    if (typeof row2?.label_plain !== "string" || typeof row2.value_plain !== "string") continue;
    const tr = body.insertRow();
    const label = element("th");
    label.scope = "row";
    const value = element("td");
    appendApa(label, row2.label, row2.label_plain);
    appendApa(value, row2.value, row2.value_plain);
    tr.append(label, value);
  }
  detail.append(table);
  return detail;
}
function renderStatistics(panel, data, loadPlot) {
  if (!data || typeof data !== "object") return;
  const card = element("section");
  card.className = "lp-stats-card";
  card.setAttribute("aria-label", "SciTeX Stats");
  card.append(element("h3", "SciTeX Stats"));
  if (data.missing_effect_sizes?.length) {
    const incomplete = element("p", "Incomplete report \xB7 effect size required for " + data.missing_effect_sizes.join(", "));
    incomplete.setAttribute("role", "status");
    card.append(incomplete);
  }
  const comparisons = Object.values(data.comparisons || {});
  for (const study of comparisons) {
    if (!study || !Array.isArray(study.results) || !study.results.length) continue;
    const group = element("section");
    if (study.title) group.append(element("h4", study.title));
    if (study.note) group.append(element("p", study.note));
    const first = study.results[0] || {};
    const alpha = study.alpha ?? first.alpha;
    const power = study.power ?? first.power;
    const beta = study.beta ?? first.beta;
    const thresholds = ["\u03B1 " + number(alpha), "\u03B2 " + (Number.isFinite(beta) ? number(beta) : "not estimated")];
    if (Number.isFinite(power)) thresholds.push("Power " + number(power));
    group.append(element("p", thresholds.join(" \xB7 ")), resultTable(study.results));
    for (const row of study.results) {
      const line = row?.apa_plain ?? row?.apa?.plain;
      if (typeof line === "string" && line) {
        const report = element("p");
        appendApa(report, row.apa_segments ?? row.apa?.segments, line);
        report.className = "lp-stats-reported-line";
        group.append(report);
      }
    }
    for (const [index, row] of study.results.entries()) {
      if (!row || typeof row !== "object") continue;
      const details = detailedResult(row, index === 0);
      if (details) group.append(details);
    }
    const check = study.assumptions;
    if (Number.isFinite(check?.min_expected)) {
      group.append(element(
        "p",
        "Expected counts \xB7 minimum " + number(check.min_expected) + " \xB7 " + check.cells_below + " of " + check.cells + " below " + number(check.threshold)
      ));
    } else if (Number.isFinite(first.expected_min)) {
      group.append(element("p", "Minimum expected count \xB7 " + number(first.expected_min)));
    }
    const checks = study.checks;
    if (Array.isArray(checks?.normality?.samples)) {
      for (const sample of checks.normality.samples) {
        if (!sample || !Number.isFinite(sample.p)) continue;
        group.append(element(
          "p",
          "Shapiro\u2013Wilk \xB7 " + sample.sample + " \xB7 W " + number(sample.W) + " \xB7 p " + number(sample.p)
        ));
      }
    }
    const variance = checks?.equal_variance?.brown_forsythe;
    if (Number.isFinite(variance?.p)) {
      group.append(element("p", "Brown\u2013Forsythe \xB7 F " + number(variance.statistic) + " \xB7 p " + number(variance.p)));
    }
    if (study.agreement) group.append(element("p", study.agreement));
    if (typeof study.visual === "string" && loadPlot) {
      const plot = element("figure");
      loadPlot(study.visual, plot, study.title, study.visual_sha256);
      group.append(plot);
    }
    card.append(group);
  }
  panel.append(card);
}

// src/scitex_live_paper/_django/static/live_paper/js/check-scope.js
var SCOPE = {
  sentence: "The evidence behind this sentence was checked. What it concludes is up to the authors.",
  figure: "Checked up to this figure. What the text concludes from it is up to the authors.",
  value: "Checked up to this value. What the sentence concludes is up to the authors."
};
function isAuthorInterpretation(claim, entry) {
  const relation = entry?.evidence_relation ?? claim?.extras?.evidence_relation ?? claim?.extras?.metadata?.evidence_relation;
  return relation === "author_interpretation";
}
function scopeText(claim, entry) {
  if (entry?.state !== "supported") return null;
  const verdict = entry.verification?.verdict;
  if (verdict && verdict !== "verified") return null;
  if (isAuthorInterpretation(claim, entry)) return null;
  const type = String(claim?.claim_type ?? "").toLowerCase();
  if (type === "citation") return null;
  return t(SCOPE[claimKind(claim)] ?? SCOPE.value);
}

// src/scitex_live_paper/_django/static/live_paper/js/hash-display.js
function displayHash(value) {
  const hash = String(value ?? "");
  const digest = hash.replace(/^sha256:/i, "");
  const exact = document.createElement("code");
  exact.textContent = hash;
  if (!/^[a-f0-9]{32,}$/i.test(digest)) return exact;
  const wrapper = document.createElement("span");
  wrapper.className = "lp-hash-display";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lp-hash-display-copy";
  button.textContent = digest.slice(0, 7) + "..." + digest.slice(-6);
  button.title = hash;
  button.setAttribute("aria-label", t("Copy full hash: {hash}", { hash }));
  exact.className = "lp-hash-display-exact";
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(hash);
    } catch {
      wrapper.classList.add("lp-hash-display-selectable");
      const range = document.createRange();
      range.selectNodeContents(exact);
      const selection = window.getSelection();
      selection?.removeAllRanges();
      selection?.addRange(range);
    }
  });
  button.addEventListener("copy", (event) => {
    if (!event.clipboardData) return;
    event.clipboardData.setData("text/plain", hash);
    event.preventDefault();
  });
  wrapper.append(button, exact);
  return wrapper;
}

// src/scitex_live_paper/_django/static/live_paper/js/verification.js
var LEVEL_NAMES = ["Record match", "Source match", "Re-run match", "Clean-room match"];
function levelName(n, node) {
  return t(LEVEL_NAMES[n - 1] ?? "Verified", {}, node);
}
function verificationChip(entry, node) {
  if (entry?.state === "declared_exception") return null;
  const block = entry?.verification;
  const verdict = block?.verdict;
  if (!["verified", "unverifiable", "contradicted"].includes(verdict)) return null;
  const level = Number.isInteger(block.achieved_level) ? block.achieved_level : 0;
  const text2 = verdict === "verified" ? levelName(level, node) : verdict === "contradicted" ? t("Does not match", {}, node) : t("Link not provable", {}, node);
  return { status: `verification-${verdict}`, text: text2, title: verificationSentence(block, node) };
}
function verificationSentence(block, node) {
  const lang = readerLanguage(node);
  const reason = block?.reason?.[lang] ?? block?.reason?.en ?? "";
  const level = Number.isInteger(block?.achieved_level) ? block.achieved_level : 0;
  const own = block?.label?.[lang];
  if (own && block?.verdict !== "verified") return own;
  if (block?.verdict === "verified") {
    return levelName(level, node) + (reason ? `: ${reason}` : "");
  }
  if (block?.verdict === "contradicted") {
    return t("The result does not match{reason}", { reason: reason ? ` (${reason})` : "" }, node);
  }
  return t(
    "The link cannot be proven{reason}; the result may still be right",
    { reason: reason ? ` (${reason})` : "" },
    node
  );
}
function verificationLine(entry, node) {
  const chip = verificationChip(entry, node);
  if (!chip) return null;
  const line = document.createElement("p");
  line.className = "lp-verification-line";
  line.dataset.status = chip.status;
  line.textContent = chip.title;
  const when = entry.verification.checked_at;
  if (when) line.title = localStamp(when);
  return line;
}

// src/scitex_live_paper/_django/static/live_paper/js/evidence-summary.js
var FAILURE_MARK = "\u26A0";
var NODE_GROUPS = [
  ["process", t("Runs")],
  ["input", t("Input files")],
  ["output", t("Output files")]
];
function el4(tag, className, text2) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text2 !== void 0 && text2 !== null) node.textContent = text2;
  return node;
}
function present(value) {
  return value !== null && value !== void 0;
}
function format(value) {
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}
function same(a, b) {
  try {
    return JSON.stringify(a) === JSON.stringify(b);
  } catch {
    return a === b;
  }
}
function navigation(entry, ctx) {
  const group = el4("div", "lp-claim-nav");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", t("Claim navigation"));
  const choices = [
    [t("\u2190 Previous claim"), "lp-prev-claim", step(ctx.readingOrder, entry.claim_id, -1)],
    [t("Next claim \u2192"), "lp-next-claim", step(ctx.readingOrder, entry.claim_id, 1)],
    // Where nothing needs a look, a warning sign would read as a warning.
    ...ctx.inspectionOrder?.length ? [[
      FAILURE_MARK + " " + t("Next needing inspection"),
      "lp-next-inspection",
      nextInspection(ctx.inspectionOrder, entry.claim_id)
    ]] : []
  ];
  for (const [label, className, target] of choices) {
    const button = el4("button", "stx-button " + className, label);
    button.type = "button";
    if (target === null) button.disabled = true;
    else {
      button.dataset.targetClaim = target;
      button.addEventListener("click", () => ctx.navigate(target));
    }
    group.append(button);
  }
  return group;
}
function values(entry, sourceLinks, figure) {
  const source = entry.source || {};
  const list = el4("dl", "lp-claim-values");
  const row = (term, ...description) => {
    const dd = el4("dd");
    dd.append(...description);
    list.append(el4("dt", null, term), dd);
    return dd;
  };
  const absent = (text2) => el4("span", "lp-value-absent", text2);
  const code = (value) => el4("code", null, format(value));
  const shown = (value) => el4("code", null, displayValue(value, entry.stated_text) ?? format(value));
  const details = el4("details", "lp-claim-verification-details");
  details.append(el4("summary", null, t("Verification details")));
  const stated = figure ? el4("code", null, figureName(figure)) : present(entry.stated_value) ? shown(entry.stated_value) : absent(t("not stated"));
  row(t("Stated value"), stated);
  if (source.value_reported) {
    const differs = present(entry.stated_value) && !same(source.value, entry.stated_value);
    const dd = row(
      t("Source value"),
      shown(source.value),
      differs ? el4("strong", null, " \u2260 " + t("differs from the stated value")) : ""
    );
    if (differs) dd.className = "lp-value-differs";
  } else {
    row(t("Source value"), absent(t("not reported by the evidence provider")));
  }
  row(t("Source"), source.file ? fileNameElement(document, source.file, sourceLinks) : absent(t("none linked")));
  const place = placeText(source.locator);
  row(t("Locator"), place ? code(place) : absent(t("none")));
  const where = entry.location || {};
  if (where.file) row(t("In the text"), code(where.file + (where.line ? ":" + where.line : "")));
  const verdict = entry.provider_status;
  if (verdict?.name) {
    row(t("Provider verdict"), code(verdict.name + (present(verdict.code) ? " (" + verdict.code + ")" : "")));
  }
  return list;
}
function broke(entry) {
  const failing = entry.failing_nodes || [];
  const box = el4("div", "lp-claim-evidence-broke");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", t("Where the evidence broke"));
  box.append(el4("p", null, t("Where the evidence broke") + ":"));
  const list = el4("ul", "lp-failing-nodes");
  for (const node of failing) {
    const item = el4("li");
    item.dataset.failure = node.failure || "";
    const name = String(node.label ?? "").split("/").filter(Boolean).pop() || node.label;
    const file = el4("code", null, name);
    file.title = node.label;
    item.append(
      el4("span", "lp-failure-badge", FAILURE_MARK + " " + t(node.failure_label || node.failure || "")),
      " ",
      file,
      node.detail ? " \u2014 " + plainText(node.detail) : ""
    );
    list.append(item);
  }
  box.append(list);
  return box;
}
function nodeList(graph) {
  const nodes = Array.isArray(graph?.nodes) ? graph.nodes : [];
  const box = el4("div", "lp-graph-node-groups");
  for (const [kind, title] of NODE_GROUPS) {
    const group = nodes.filter((node) => node.kind === kind);
    if (!group.length) continue;
    box.append(el4("h4", null, `${title} (${group.length})`));
    const list = el4("ul", "lp-graph-node-list");
    list.dataset.kind = kind;
    for (const node of group) {
      const item = el4("li");
      const script = kind === "process" && typeof node.script?.file === "string" ? node.script.file : null;
      item.append(el4("code", null, script || node.label));
      if (script && script !== node.label) item.append(" \xB7 " + node.label);
      if (node.hash) item.append(" ", displayHash(node.hash));
      if (node.external) item.append(" (" + t("external") + ")");
      if (node.failure) item.append(el4("span", "lp-failure-badge", " " + FAILURE_MARK + " " + node.failure.kind));
      list.append(item);
    }
    box.append(list);
  }
  return box.childElementCount ? box : null;
}
function plainText(text2) {
  return String(text2 ?? "").replace(/\|([^|\n]+)\|/g, "$1").replace(/\s+/g, " ").trim();
}
function verdictText(entry, node) {
  const label = String(entry.label ?? entry.state ?? "").trim();
  const sentence = label ? t(label[0].toUpperCase() + label.slice(1).toLowerCase(), {}, node) : "";
  if (readerLanguage(node) === "ja" && entry.verification?.label?.ja) {
    return [entry.symbol, sentence].filter(Boolean).join(" ");
  }
  const reason = plainText(entry.reason);
  return [entry.symbol, sentence + (reason ? ": " + reason : "")].filter(Boolean).join(" ");
}
function renderEvidenceSummary(pane, entry, ctx) {
  const box = el4("section", "lp-evidence-summary");
  box.setAttribute("aria-label", t("Evidence assessment"));
  const holds = ctx.holds !== false || entry.state !== "supported";
  const state = el4("p", "lp-claim-status lp-evidence-state", holds ? verdictText(entry, pane) : t("When the paper was made: {verdict}", { verdict: verdictText({ ...entry, symbol: "" }, pane) }, pane));
  state.dataset.status = holds ? entry.state : "recorded";
  box.append(state);
  const verdict = verificationLine(entry, pane);
  if (verdict) {
    if (!holds) verdict.dataset.status = "recorded";
    box.append(verdict);
  }
  if (ctx.scope) box.append(el4("p", "lp-check-scope", ctx.scope));
  const file = entry.source?.file;
  if (file) {
    const source = el4("p", "lp-claim-source", t("Source: "));
    source.append(fileNameElement(document, file, ctx.sourceLinks));
    box.append(source);
  }
  if (entry.failing_nodes?.length) box.append(broke(entry));
  box.append(navigation(entry, ctx));
  pane.append(box);
  const more = ctx.more;
  if (more) {
    more.append(el4("p", "lp-claim-position", positionText(ctx.readingOrder, ctx.inspectionOrder, entry.claim_id, t)));
    const quoted = ctx.figure?.caption ?? (ctx.figure ? null : entry.stated_text);
    if (quoted) {
      const quote = el4("p", "lp-claim-quote");
      quote.append(el4("q", null, plainText(quoted)));
      more.append(quote);
    }
    more.append(el4("h4", null, t("Stated vs source")), values(entry, ctx.sourceLinks, ctx.figure));
    if (Array.isArray(entry.details) && entry.details.length) {
      const checks = el4("ul", "lp-claim-checks");
      checks.setAttribute("aria-label", t("Provider checks"));
      for (const detail of entry.details) checks.append(el4("li", null, plainText(format(detail))));
      more.append(el4("h4", null, t("Checks")), checks);
    }
  }
  return box;
}
function renderGraphNodes(container, entry) {
  const nodes = nodeList(entry.graph);
  const box = el4("section", "lp-graph-nodes");
  box.setAttribute("aria-label", t("Evidence graph nodes"));
  box.append(el4("h4", null, t("Runs and files in the claim graph")));
  if (nodes) box.append(nodes);
  else if (entry.graph_error) box.append(el4("p", "lp-claim-dag-empty", t("No evidence graph: {reason}", { reason: plainText(entry.graph_error) })));
  else return null;
  container.append(box);
  return box;
}

// src/scitex_live_paper/_django/static/live_paper/js/source-page.js
var APP_PAGE = /^\/apps\/([A-Za-z0-9][A-Za-z0-9_-]{0,39})(?:\/|$)/;
function sourcePageAddress(url, base) {
  if (typeof url !== "string" || !url.startsWith("/")) return null;
  if (/[^\u0021-\u007e]|\\/.test(url)) return null;
  try {
    const here = new URL(base);
    if (here.protocol !== "https:" && here.protocol !== "http:") return null;
    const there = new URL(url, here);
    if (there.origin !== here.origin || there.username || there.password) return null;
    if (/%(?:2f|5c|[01][0-9a-f]|7f)/i.test(there.pathname)) return null;
    return APP_PAGE.test(there.pathname) ? there.href : null;
  } catch {
    return null;
  }
}
function sourcePageElement(doc, page) {
  const base = doc.defaultView?.location.href;
  const address = sourcePageAddress(page?.url, base);
  if (!address) return null;
  const [, app] = APP_PAGE.exec(new URL(address).pathname);
  const box = doc.createElement("div");
  box.className = "lp-source-page";
  const link2 = doc.createElement("a");
  link2.className = "stx-button lp-source-page-link";
  link2.href = address;
  link2.target = "_blank";
  link2.rel = "noopener noreferrer";
  link2.textContent = typeof page.label === "string" && page.label ? page.label : t("Open the source page");
  const where = doc.createElement("p");
  where.className = "lp-source-page-app";
  where.textContent = t("Opens a page of the app {app} in a new tab. It is not part of this check.", { app });
  box.append(link2, where);
  return box;
}

// src/scitex_live_paper/_django/static/live_paper/js/evidence-chain.js
var ORDER = { claim: 0, output: 1, process: 2, input: 3 };
var KIND2 = { claim: "claim", output: "output", process: "run", input: "input" };
var SHOWN = 8;
var GROUP = 3;
var WORST = ["failed", "changed", "checking", "unchecked", "recorded", "suspect", "exception", "verified", "step"];
var openStacks = /* @__PURE__ */ new Map();
function el5(tag, className, text2) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text2 !== void 0 && text2 !== null) node.textContent = text2;
  return node;
}
function baseName(path) {
  return String(path ?? "").split("/").filter(Boolean).pop() || String(path ?? "");
}
function nodeState(node, claimId) {
  if (node.kind === "claim") {
    const now2 = groupOf(node.label) ?? (node.starts ? groupOf(claimId) : null) ?? "recorded";
    return node.state === "not_supported" && now2 !== "changed" ? "failed" : now2;
  }
  if (!node.file_key && !node.failure) return "step";
  const now = fileGroup(node.file_key);
  return node.failure && now !== "changed" ? now === "unchecked" ? now : "failed" : now;
}
var WORD = {
  verified: "unchanged since the record",
  changed: "changed since the record",
  failed: "failed",
  suspect: "not confirmed",
  exception: "outside the check",
  checking: "being checked",
  recorded: "as of the record",
  unchecked: "not checked",
  step: "a step: the record names no file for it"
};
var NAME = { claim: "Claim", output: "Output", process: "Run", input: "Input" };
function buildChain(body, { stateKey } = {}) {
  const chain = body?.chain;
  if (!chain || !Array.isArray(chain.nodes) || !chain.nodes.length) return null;
  const nodes = new Map(chain.nodes.map((node) => [node.id, node]));
  const sources = /* @__PURE__ */ new Map();
  for (const { source, target } of chain.edges || []) {
    if (!nodes.has(source) || !nodes.has(target)) continue;
    if (!sources.has(target)) sources.set(target, []);
    sources.get(target).push(source);
  }
  const stackOf = /* @__PURE__ */ new Map();
  for (const stack of body.drawing?.stacks || []) {
    for (const member of stack.members || []) stackOf.set(member, stack.id);
  }
  const opened = openStacks.get(stateKey) ?? /* @__PURE__ */ new Set();
  openStacks.set(stateKey, opened);
  const buttons = [];
  const shown = /* @__PURE__ */ new Set();
  const toggles = [];
  function row(node) {
    const state = nodeState(node, stateKey);
    const button = el5("button", "lp-graph-node lp-chain-row");
    button.type = "button";
    button.dataset.nodeId = node.id;
    button.dataset.nodeIndex = String(node.index);
    button.dataset.state = state;
    button.setAttribute("aria-pressed", "false");
    const path = node.kind === "process" && node.file ? node.file : node.label;
    const words2 = state === "step" && /\s/.test(String(path ?? ""));
    const name = node.kind === "claim" ? node.label ?? "claim" : words2 ? String(path) : baseName(path);
    button.title = path ?? "";
    button.setAttribute("aria-label", `${t(NAME[node.kind] ?? node.kind)} ${path ?? name}, ${t(WORD[state])}` + (node.failure_label ? ` (${t(node.failure_label)})` : ""));
    button.append(
      el5("span", "lp-chain-icon", ICONS[state]),
      el5("span", "lp-chain-kind", t(KIND2[node.kind] ?? node.kind)),
      el5("span", "lp-chain-name", name)
    );
    const detail = [
      node.failure_label && t(node.failure_label),
      node.detail,
      state !== "verified" && !node.failure_label && node.kind !== "claim" && t(WORD[state])
    ].filter(Boolean);
    if (detail.length) button.append(el5("span", "lp-chain-detail", detail.join(" \u2014 ")));
    buttons.push(button);
    return button;
  }
  function children(id) {
    const ids = [...new Set(sources.get(id) || [])].map((source) => nodes.get(source)).sort((a, b) => (ORDER[a.kind] ?? 9) - (ORDER[b.kind] ?? 9) || String(a.label).localeCompare(String(b.label), void 0, { numeric: true }));
    const list = el5("ul", "lp-chain-children");
    list.setAttribute("role", "group");
    const groups = [];
    const group = window.LivePaperGraphFigure?.groupSiblings;
    if (!stackOf.size && group) {
      for (const g of group(ids.map((n) => ({ id: n.id, kind: n.kind, text: String(n.label) })), SHOWN)) {
        const members = g.members.map((member) => nodes.get(member));
        groups.push(g.label ? { stack: g.label, members } : members[0]);
      }
    } else {
      const byStack = /* @__PURE__ */ new Map();
      for (const node of ids) {
        const key = stackOf.get(node.id) ?? autoStack(node, ids);
        if (!key) {
          groups.push(node);
          continue;
        }
        if (!byStack.has(key)) {
          byStack.set(key, []);
          groups.push({ stack: key, members: byStack.get(key) });
        }
        byStack.get(key).push(node);
      }
    }
    const items = groups.flatMap((group2) => !group2.stack ? [item(group2)] : group2.members.length > 1 ? [stackItem(group2.stack, group2.members)] : group2.members.map(item));
    items.slice(0, SHOWN).forEach((entry) => list.append(entry));
    if (items.length > SHOWN) list.append(moreItem(items.slice(SHOWN)));
    return items.length ? list : null;
  }
  function autoStack(node, siblings) {
    if (node.kind !== "input") return null;
    const key = pattern(node.label);
    if (!key) return null;
    return siblings.filter((other) => other.kind === "input" && pattern(other.label) === key).length >= GROUP ? key : null;
  }
  function item(node) {
    const li = el5("li", "lp-chain-item");
    li.setAttribute("role", "treeitem");
    li.append(row(node));
    if (shown.has(node.id)) {
      li.append(el5("span", "lp-chain-again", t("shown above")));
      return li;
    }
    shown.add(node.id);
    const below = children(node.id);
    if (below) li.append(below);
    return li;
  }
  function stackItem(key, members) {
    const li = el5("li", "lp-chain-item lp-chain-stack-item");
    li.setAttribute("role", "treeitem");
    const states2 = members.map((node) => nodeState(node, stateKey));
    const state = WORST.find((name) => states2.includes(name)) ?? "recorded";
    const toggle = el5("button", "lp-chain-row lp-chain-stack");
    toggle.type = "button";
    toggle.dataset.state = state;
    toggle.dataset.stack = key;
    const label = /[*?]/.test(key) ? key : pattern(members[0]?.label) ?? key;
    toggle.title = label;
    const chevron = el5("span", "lp-chain-chevron", "\u25B8");
    chevron.setAttribute("aria-hidden", "true");
    toggle.append(
      el5("span", "lp-chain-icon", ICONS[state]),
      el5("span", "lp-chain-kind", t("inputs")),
      el5("span", "lp-chain-name", `${shortPath(label)} (${members.length})`),
      chevron
    );
    const list = el5("ul", "lp-chain-children");
    list.setAttribute("role", "group");
    for (const node of members) list.append(item(node));
    const set = (open) => {
      list.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      li.setAttribute("aria-expanded", String(open));
      if (open) opened.add(key);
      else opened.delete(key);
    };
    set(opened.has(key));
    toggle.addEventListener("click", () => set(list.hidden));
    li.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !list.hidden) {
        event.preventDefault();
        set(false);
        toggle.focus();
      }
    });
    toggles.push(set);
    li.append(toggle, list);
    return li;
  }
  function moreItem(rest) {
    const li = el5("li", "lp-chain-item");
    const toggle = el5("button", "lp-chain-row lp-chain-more");
    toggle.type = "button";
    toggle.append(el5("span", "lp-chain-name", t("{n} more", { n: rest.length })));
    toggle.addEventListener("click", () => {
      li.replaceWith(...rest);
    }, { once: true });
    li.append(toggle);
    return li;
  }
  const root2 = el5("ul", "lp-chain");
  root2.setAttribute("role", "tree");
  root2.setAttribute("aria-label", t("Evidence chain"));
  const starts = chain.nodes.filter((node) => !(chain.edges || []).some((edge) => edge.source === node.id));
  for (const node of starts) node.starts = true;
  if (starts.some((node) => node.kind === "claim")) {
    starts.splice(0, starts.length, ...starts.filter((node) => node.kind === "claim"));
  }
  for (const node of starts) root2.append(item(node));
  root2.addEventListener("lp-graph-stacks", (event) => {
    for (const set of toggles) set(Boolean(event.detail?.expanded));
  });
  root2.dataset.stacks = String(toggles.length);
  return { root: root2, buttons };
}
function shortPath(path) {
  const parts = String(path).split("/").filter(Boolean);
  return parts.length > 3 ? "\u2026/" + parts.slice(-3).join("/") : String(path);
}
function pattern(path) {
  const match = /^(.*\/)?[^/]+(\.[A-Za-z0-9]+)$/.exec(String(path ?? ""));
  return match ? `${match[1] ?? ""}*${match[2]}` : null;
}

// src/scitex_live_paper/_renderer/assets/graph-figure.js
(function() {
  "use strict";
  function ja() {
    return /^ja/i.test(document.documentElement.lang);
  }
  var PRESSED = "3px solid #1769aa";
  var HOVER = "2px solid rgba(23, 105, 170, 0.55)";
  function pct(value, total) {
    return (100 * value / total).toFixed(3) + "%";
  }
  function outline(button) {
    var pressed = button.getAttribute("aria-pressed") === "true";
    button.style.outline = pressed ? PRESSED : button.dataset.hover ? HOVER : "";
  }
  function build(drawing, options) {
    var opts = options || {};
    var root2 = document.createElement("div");
    root2.className = "lp-graph-figure";
    root2.style.position = "relative";
    root2.style.isolation = "isolate";
    root2.style.containerType = "inline-size";
    var w = drawing.width;
    var h = drawing.height;
    root2.style.width = "var(--lp-graph-width, min(100%, " + w + "px, max(calc(var(--lp-graph-max-height, 60vh) * " + (w / h).toFixed(4) + "), " + Math.round(0.75 * w) + "px)))";
    root2.style.maxWidth = "none";
    root2.style.marginInline = "auto";
    root2.style.aspectRatio = drawing.width + " / " + drawing.height;
    root2.style.background = "#ffffff";
    root2.dataset.engine = drawing.engine || "";
    var img = document.createElement("img");
    img.className = "lp-graph-image";
    img.src = drawing.src;
    img.alt = opts.alt || "Claim graph";
    img.width = Math.round(drawing.width);
    img.height = Math.round(drawing.height);
    img.style.display = "block";
    img.style.width = "100%";
    img.style.height = "auto";
    img.draggable = false;
    root2.appendChild(img);
    function nodeButton(node) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "lp-graph-node";
      button.dataset.nodeId = node.id;
      button.dataset.nodeIndex = String(node.index);
      button.setAttribute("aria-label", node.label);
      button.setAttribute("aria-pressed", "false");
      button.title = node.label;
      button.style.margin = "0";
      button.style.padding = "0";
      button.style.border = "0";
      button.style.borderRadius = "6px";
      button.style.background = "transparent";
      button.style.cursor = "pointer";
      button.style.outlineOffset = "2px";
      button.addEventListener("pointerenter", function() {
        button.dataset.hover = "1";
        outline(button);
      });
      button.addEventListener("pointerleave", function() {
        delete button.dataset.hover;
        outline(button);
      });
      new MutationObserver(function() {
        outline(button);
      }).observe(button, { attributes: true, attributeFilter: ["aria-pressed"] });
      if (opts.onSelect) {
        button.addEventListener("click", function() {
          opts.onSelect(node, button);
        });
      }
      if (opts.onPreview) {
        button.addEventListener("focus", function() {
          opts.onPreview(node, button);
        });
      }
      return button;
    }
    var stacks = validStacks(drawing);
    var stackOf = {};
    stacks.forEach(function(stack) {
      stack.members.forEach(function(id) {
        stackOf[id] = stack;
      });
    });
    var buttons = [];
    (drawing.nodes || []).forEach(function(node) {
      var button = nodeButton(node);
      buttons.push(button);
      var stack = stackOf[node.id];
      if (stack) {
        (stack.buttons = stack.buttons || []).push({ node, button });
        return;
      }
      var box = node.box;
      button.style.position = "absolute";
      button.style.left = pct(box[0], drawing.width);
      button.style.top = pct(box[1], drawing.height);
      button.style.width = pct(box[2], drawing.width);
      button.style.height = pct(box[3], drawing.height);
      root2.appendChild(button);
    });
    function reserve() {
      var below = 0;
      root2.querySelectorAll(".lp-graph-stack").forEach(function(holder) {
        if (holder.querySelector('[aria-expanded="true"]')) {
          below = Math.max(below, holder.offsetTop + holder.offsetHeight - root2.clientHeight);
        }
      });
      root2.style.marginBottom = below > 0 ? Math.ceil(below + 6) + "px" : "";
    }
    var toggles = stacks.filter(function(stack) {
      return stack.buttons;
    }).map(function(stack) {
      return mountStack(root2, drawing, stack, opts.stateKey, reserve);
    });
    if (toggles.length) {
      if (window.ResizeObserver) new ResizeObserver(reserve).observe(root2);
      root2.dataset.stacks = String(toggles.length);
      root2.addEventListener("lp-graph-stacks", function(event) {
        var expanded = !!(event.detail && event.detail.expanded);
        toggles.forEach(function(toggle) {
          toggle.set(expanded);
        });
      });
    }
    return { root: root2, buttons };
  }
  function validStacks(drawing) {
    if (!Array.isArray(drawing.stacks)) return [];
    var drawn = {};
    (drawing.nodes || []).forEach(function(node) {
      drawn[node.id] = true;
    });
    var taken = {};
    var out = [];
    drawing.stacks.forEach(function(stack) {
      if (!stack || typeof stack.id !== "string" || !Array.isArray(stack.members) || !Array.isArray(stack.box) || stack.box.length !== 4) return;
      var members = stack.members.filter(function(id) {
        var ok = typeof id === "string" && drawn[id] && !taken[id];
        if (ok) taken[id] = true;
        return ok;
      });
      if (members.length > 1) out.push({ id: stack.id, box: stack.box, members });
    });
    return out;
  }
  var opened = /* @__PURE__ */ new Map();
  function stackName(texts) {
    var dirs = texts.map(function(t2) {
      return t2.slice(0, t2.lastIndexOf("/") + 1);
    });
    var dir = dirs.every(function(d) {
      return d === dirs[0];
    }) ? dirs[0] : "";
    var exts = texts.map(function(t2) {
      var base = t2.slice(t2.lastIndexOf("/") + 1);
      var dot = base.lastIndexOf(".");
      return dot > 0 ? base.slice(dot) : "";
    });
    var ext = exts.every(function(e) {
      return e === exts[0];
    }) ? exts[0] : "";
    return dir + "*" + ext;
  }
  function shortHash(hash) {
    if (typeof hash !== "string" || !hash) return "";
    return hash.slice(hash.indexOf(":") + 1).slice(0, 8);
  }
  function units(n, drawing) {
    return "calc(" + n + " * " + (100 / drawing.width).toFixed(5) + "cqw)";
  }
  var BADGE_FONT = 24;
  function badgeStyle(drawing, expanded) {
    return expanded ? { position: "static", transform: "none", marginInlineStart: "6px", fontSize: "11px" } : {
      position: "absolute",
      transform: "translateY(-50%)",
      marginInlineStart: "0",
      fontSize: "min(11px, " + units(BADGE_FONT, drawing) + ")"
    };
  }
  function badge(text2) {
    var mark = document.createElement("span");
    mark.className = "lp-graph-stack-badge";
    mark.setAttribute("aria-hidden", "true");
    mark.textContent = text2;
    Object.assign(mark.style, {
      // At the box's left: never cut off where the box meets the edge of a
      // narrow screen.
      left: "0.6em",
      top: "0",
      display: "inline-block",
      minWidth: "1.6em",
      padding: "0 0.4em",
      borderRadius: "999px",
      background: "#1769aa",
      color: "#ffffff",
      fontFamily: "system-ui, sans-serif",
      fontWeight: "600",
      lineHeight: "1.3",
      textAlign: "center",
      boxShadow: "0 1px 3px rgb(0 0 0 / 0.3)",
      pointerEvents: "none",
      whiteSpace: "nowrap"
    });
    return mark;
  }
  function mountStack(root2, drawing, stack, stateKey, reserve) {
    var box = stack.box;
    var count = stack.buttons.length;
    var texts = stack.buttons.map(function(m) {
      return m.node.text || m.node.label;
    });
    var name = stackName(texts) + " (" + count + ")";
    var key = stateKey ? stateKey + "\0" + stack.id : null;
    var holder = document.createElement("div");
    holder.className = "lp-graph-stack";
    holder.dataset.stackId = stack.id;
    Object.assign(holder.style, {
      position: "absolute",
      top: pct(box[1], drawing.height),
      zIndex: "1",
      minWidth: pct(box[2], drawing.width),
      height: pct(box[3], drawing.height)
    });
    if (box[0] + box[2] / 2 > drawing.width * 0.6) {
      holder.style.right = pct(drawing.width - box[0] - box[2], drawing.width);
    } else {
      holder.style.left = pct(box[0], drawing.width);
    }
    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "lp-graph-stack-toggle";
    toggle.setAttribute("aria-expanded", "false");
    toggle.title = ja() ? name + "\uFF1A\u9078\u3076\u3068 " + count + "\u4EF6\u306E\u30D5\u30A1\u30A4\u30EB\u3092\u8868\u793A" : name + " \xB7 click to list the " + count + " files";
    var title = document.createElement("span");
    title.className = "lp-graph-stack-title";
    title.textContent = name;
    var mark = badge("+" + count);
    toggle.append(title, mark);
    Object.assign(toggle.style, {
      position: "relative",
      display: "block",
      width: "100%",
      height: "100%",
      margin: "0",
      padding: "0",
      border: "0",
      borderRadius: "6px",
      background: "transparent",
      color: "#1f2328",
      cursor: "pointer",
      outlineOffset: "2px",
      textAlign: "start",
      font: "600 12px/1.3 system-ui, sans-serif"
    });
    var list = document.createElement("div");
    list.className = "lp-graph-stack-members";
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", name);
    list.hidden = true;
    Object.assign(list.style, {
      flexDirection: "column",
      gap: "2px",
      padding: "2px 4px 4px",
      maxHeight: "16em",
      overflowY: "auto"
    });
    stack.buttons.forEach(function(member) {
      var button = member.button;
      button.dataset.stackId = stack.id;
      Object.assign(button.style, {
        position: "relative",
        display: "flex",
        justifyContent: "space-between",
        gap: "10px",
        alignItems: "baseline",
        width: "100%",
        minHeight: "24px",
        padding: "3px 6px",
        border: "1px solid #d0d7de",
        background: "#f6f8fa",
        color: "#1f2328",
        font: "12px/1.3 system-ui, sans-serif",
        textAlign: "start",
        whiteSpace: "nowrap"
      });
      var label = document.createElement("span");
      label.className = "lp-graph-stack-member-label";
      label.textContent = member.node.text || member.node.label;
      var hash = shortHash(member.node.hash);
      button.append(label);
      if (hash) {
        var code = document.createElement("code");
        code.className = "lp-graph-stack-member-hash";
        code.textContent = hash;
        Object.assign(code.style, { font: "11px ui-monospace, monospace", opacity: "0.7" });
        button.append(code);
      }
      list.append(button);
    });
    holder.append(toggle, list);
    root2.appendChild(holder);
    function pressed() {
      return stack.buttons.some(function(m) {
        return m.button.getAttribute("aria-pressed") === "true";
      });
    }
    function paint() {
      var expanded = toggle.getAttribute("aria-expanded") === "true";
      toggle.style.outline = !expanded && pressed() ? PRESSED : toggle.dataset.hover ? HOVER : "";
    }
    function set(expanded) {
      toggle.setAttribute("aria-expanded", String(expanded));
      toggle.setAttribute("aria-label", name + (ja() ? expanded ? "\u3001\u958B\u3044\u3066\u3044\u307E\u3059" : "\u3001\u307E\u3068\u3081\u3066\u3044\u307E\u3059" : expanded ? ", expanded" : ", stacked"));
      list.hidden = !expanded;
      list.style.display = expanded ? "flex" : "none";
      mark.textContent = expanded ? "\u2212" : "+" + count;
      Object.assign(mark.style, badgeStyle(drawing, expanded));
      title.style.display = expanded ? "inline" : "none";
      toggle.style.padding = expanded ? "4px 6px" : "0";
      toggle.style.height = expanded ? "auto" : "100%";
      Object.assign(holder.style, expanded ? {
        height: "auto",
        background: "#ffffff",
        border: "1px solid #8c959f",
        borderRadius: "8px",
        boxShadow: "0 6px 18px rgb(0 0 0 / 0.18)",
        zIndex: "2",
        width: "max-content",
        maxWidth: "min(28em, 100%)"
      } : {
        height: pct(box[3], drawing.height),
        background: "transparent",
        border: "0",
        boxShadow: "none",
        zIndex: "1",
        width: pct(box[2], drawing.width),
        maxWidth: ""
      });
      if (key) {
        if (expanded) opened.set(key, true);
        else opened.delete(key);
      }
      paint();
      reserve();
    }
    toggle.addEventListener("click", function() {
      set(toggle.getAttribute("aria-expanded") !== "true");
    });
    holder.addEventListener("keydown", function(event) {
      if (event.key !== "Escape" || list.hidden) return;
      event.preventDefault();
      event.stopPropagation();
      set(false);
      toggle.focus();
    });
    toggle.addEventListener("pointerenter", function() {
      toggle.dataset.hover = "1";
      paint();
    });
    toggle.addEventListener("pointerleave", function() {
      delete toggle.dataset.hover;
      paint();
    });
    stack.buttons.forEach(function(m) {
      new MutationObserver(paint).observe(m.button, { attributes: true, attributeFilter: ["aria-pressed"] });
    });
    set(!!(key && opened.get(key)));
    return { set };
  }
  function press(buttons, selected) {
    buttons.forEach(function(button) {
      button.setAttribute("aria-pressed", String(button === selected));
    });
  }
  window.LivePaperGraphFigure = Object.assign(
    window.LivePaperGraphFigure || {},
    { build, press, stackName }
  );
})();

// src/scitex_live_paper/_renderer/assets/graph-layout.js
(function() {
  "use strict";
  var JA2 = typeof document !== "undefined" && /^ja/i.test(document.documentElement?.lang || "");
  var KIND_WORD = JA2 ? { process: "\u51E6\u7406", input: "\u5165\u529B", output: "\u51FA\u529B", claim: "\u6570\u5024" } : { process: "Run", input: "Input", output: "Output", claim: "Claim" };
  var KIND_LINE = JA2 ? KIND_WORD : { process: "Processing", input: "Input", output: "Output", claim: "Claim" };
  var FILL = { input: "#f6f8fa", output: "#f6f8fa", process: "#e8f1fb", claim: "#e6f4ea", other: "#f6f8fa" };
  var STROKE = { input: "#57606a", output: "#57606a", process: "#1769aa", claim: "#1a7f37", other: "#57606a" };
  var TITLE_PX = 12;
  var LINE_PX = 11;
  var LINE_H = 16;
  var PAD = 10;
  var COL_GAP = 72;
  var ROW_GAP = 20;
  var SHOWN2 = 5;
  var SHOWN_GROUPS = 8;
  var MAX_CHARS = 42;
  var BADGE_ROOM = 14;
  var BADGE_OVER = 8;
  function nodeText(node) {
    var script = node.script && typeof node.script === "object" ? node.script : null;
    return String(script && script.file || node.label || node.id);
  }
  function nodeHash(node) {
    var script = node.script && typeof node.script === "object" ? node.script : null;
    var hash = script && script.hash || node.hash;
    return typeof hash === "string" ? hash : null;
  }
  function nodeLabel(node) {
    var failure2 = node.failure && typeof node.failure === "object" ? node.failure : null;
    return (KIND_WORD[node.kind] || "Node") + " " + nodeText(node) + (failure2 ? " (evidence broke here: " + failure2.kind + ")" : "");
  }
  function folder(path) {
    return path.slice(0, path.lastIndexOf("/") + 1);
  }
  function extension(path) {
    var base = path.slice(path.lastIndexOf("/") + 1);
    var dot = base.lastIndexOf(".");
    return dot > 0 ? base.slice(dot) : "";
  }
  function lastParts(path) {
    var parts = path.split("/").filter(Boolean);
    return parts.length > 3 ? "\u2026/" + parts.slice(-3).join("/") : path;
  }
  function shorten(text2) {
    return text2.length <= MAX_CHARS ? text2 : "\u2026" + text2.slice(text2.length - MAX_CHARS + 1);
  }
  function escapeXml(text2) {
    return String(text2).replace(/[&<>"]/g, function(c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function commonFolder(paths) {
    var parts = paths.map(function(p) {
      return folder(p).split("/").filter(Boolean);
    });
    var shared = [];
    for (var i = 0; parts.every(function(q) {
      return i < q.length && q[i] === parts[0][i];
    }); i++) {
      shared.push(parts[0][i]);
    }
    return shared.length ? shared.join("/") + "/" : "";
  }
  function groupSiblings(items, limit) {
    var groups = [];
    var byKey = {};
    items.forEach(function(item) {
      var groupable = item.kind === "input" || item.kind === "output";
      var dir = folder(item.text);
      var key = !groupable ? "node|" + item.id : item.kind + "|" + dir + (dir ? "" : "|" + extension(item.text));
      if (!byKey[key]) groups.push(byKey[key] = { members: [] });
      byKey[key].members.push(item);
    });
    if (groups.length > limit) {
      var merged = [];
      var byName = {};
      groups.forEach(function(group) {
        var only = group.members.length === 1 ? group.members[0] : null;
        if (!only || only.kind !== "input" && only.kind !== "output") {
          merged.push(group);
          return;
        }
        var base = only.text.slice(only.text.lastIndexOf("/") + 1);
        var key = only.kind + "|" + base;
        if (!byName[key]) merged.push(byName[key] = { members: [], name: base });
        byName[key].members.push(only);
      });
      groups = merged;
    }
    return groups.map(function(group) {
      var ids = group.members.map(function(m) {
        return m.id;
      });
      if (ids.length < 2) return { id: ids[0], label: null, members: ids };
      var texts = group.members.map(function(m) {
        return m.text;
      });
      var label = group.name ? commonFolder(texts) + "**/" + group.name : window.LivePaperGraphFigure.stackName(texts);
      return { id: "stack:" + ids[0], label, members: ids };
    });
  }
  function unitsOf(nodes, byId) {
    var sets = {};
    var order = [];
    nodes.forEach(function(n) {
      var info = byId[n.id];
      var key = [info.preds.slice().sort().join(","), info.succs.slice().sort().join(",")].join("|");
      if (!sets[key]) order.push(sets[key] = []);
      sets[key].push({ id: n.id, kind: n.kind, text: nodeText(n) });
    });
    var units = [];
    order.forEach(function(items) {
      groupSiblings(items, SHOWN_GROUPS).forEach(function(group) {
        var unit = { id: group.id, label: group.label, members: group.members };
        group.members.forEach(function(id) {
          byId[id].unit = unit;
        });
        units.push(unit);
      });
    });
    return units;
  }
  function columnsOf(units, byId) {
    var unitOf = function(id) {
      return byId[id].unit;
    };
    var layerOf = /* @__PURE__ */ new Map();
    var visiting = /* @__PURE__ */ new Set();
    function layer(unit) {
      if (layerOf.has(unit)) return layerOf.get(unit);
      if (visiting.has(unit)) return 0;
      visiting.add(unit);
      var best = 0;
      unit.members.forEach(function(id) {
        byId[id].preds.forEach(function(p) {
          var from = unitOf(p);
          if (from !== unit) best = Math.max(best, layer(from) + 1);
        });
      });
      visiting.delete(unit);
      layerOf.set(unit, best);
      return best;
    }
    var columns = [];
    units.forEach(function(unit) {
      var l = layer(unit);
      (columns[l] = columns[l] || []).push(unit);
    });
    columns = columns.filter(Boolean);
    function sweep(forward) {
      var order = forward ? columns : columns.slice().reverse();
      for (var c = 1; c < order.length; c++) {
        var prev = /* @__PURE__ */ new Map();
        order[c - 1].forEach(function(u, i) {
          prev.set(u, i);
        });
        var score = /* @__PURE__ */ new Map();
        order[c].forEach(function(u, i) {
          var near = [];
          u.members.forEach(function(id) {
            (forward ? byId[id].preds : byId[id].succs).forEach(function(o) {
              if (prev.has(unitOf(o))) near.push(prev.get(unitOf(o)));
            });
          });
          score.set(u, near.length ? near.reduce(function(a, b) {
            return a + b;
          }, 0) / near.length : i);
        });
        order[c].sort(function(a, b) {
          return score.get(a) - score.get(b);
        });
      }
    }
    sweep(true);
    sweep(false);
    sweep(true);
    return columns;
  }
  function linesOf(unit, byId) {
    var first = byId[unit.members[0]].node;
    if (unit.members.length > 1) {
      var texts = unit.members.map(function(id) {
        return nodeText(byId[id].node);
      });
      var shown = texts.slice(0, SHOWN2).map(function(t2) {
        return t2.slice(t2.lastIndexOf("/") + 1);
      });
      if (texts.length > SHOWN2) shown.push(JA2 ? "\u307B\u304B " + (texts.length - SHOWN2) + "\u4EF6" : "+" + (texts.length - SHOWN2) + " more");
      return {
        title: shorten(lastParts(unit.label || window.LivePaperGraphFigure.stackName(texts)) + " (" + texts.length + ")"),
        kind: KIND_LINE[first.kind] || "Node",
        rest: shown.map(shorten)
      };
    }
    var hash = nodeHash(first);
    var kind = (KIND_LINE[first.kind] || "Node") + (first.script ? JA2 ? " \xB7 \u30B9\u30AF\u30EA\u30D7\u30C8" : " \xB7 Script" : "") + (hash && first.kind !== "claim" ? " \xB7 " + hash.slice(hash.indexOf(":") + 1).slice(0, 6) : "");
    return { title: shorten(nodeText(first)), kind, rest: [] };
  }
  function place(columns, byId) {
    var geometry = /* @__PURE__ */ new Map();
    var x = PAD;
    var columnX = [];
    columns.forEach(function(column, c) {
      var width = 0;
      column.forEach(function(unit) {
        var text2 = linesOf(unit, byId);
        var widest = Math.max(
          text2.title.length * TITLE_PX,
          text2.kind.length * LINE_PX,
          Math.max.apply(null, [0].concat(text2.rest.map(function(r) {
            return r.length * LINE_PX;
          })))
        );
        var w = Math.max(150, Math.min(360, Math.ceil(widest * 0.6) + 2 * PAD));
        var top = unit.members.length > 1 ? BADGE_ROOM : 0;
        geometry.set(unit, { text: text2, w, top, h: 2 * PAD + top + LINE_H * (2 + text2.rest.length) });
        width = Math.max(width, w);
      });
      columnX[c] = x;
      x += width + COL_GAP;
    });
    var heights = columns.map(function(column) {
      return column.reduce(function(sum, u) {
        return sum + geometry.get(u).h;
      }, 0) + ROW_GAP * (column.length - 1);
    });
    var stacked = columns.some(function(column) {
      return column.some(function(u) {
        return u.members.length > 1;
      });
    });
    var over = stacked ? BADGE_OVER : 0;
    var height = Math.max.apply(null, heights) + 2 * PAD + over;
    columns.forEach(function(column, c) {
      var y = PAD + over + (height - 2 * PAD - over - heights[c]) / 2;
      column.forEach(function(unit) {
        var g = geometry.get(unit);
        g.x = columnX[c];
        g.y = y;
        y += g.h + ROW_GAP;
      });
    });
    return { geometry, width: x - COL_GAP + PAD, height };
  }
  function svgOf(units, byId, placed) {
    var geometry = placed.geometry;
    var parts = [];
    var drawn = /* @__PURE__ */ new Set();
    units.forEach(function(unit) {
      var from = geometry.get(unit);
      unit.members.forEach(function(id) {
        byId[id].succs.forEach(function(s) {
          var target = byId[s].unit;
          var key = unit.id + ">" + target.id;
          if (target === unit || drawn.has(key)) return;
          drawn.add(key);
          var to = geometry.get(target);
          var x1 = from.x + from.w, y1 = from.y + from.h / 2, x2 = to.x, y2 = to.y + to.h / 2;
          var bend = Math.max(24, (x2 - x1) / 2);
          parts.push('<path d="M' + x1 + " " + y1 + " C" + (x1 + bend) + " " + y1 + " " + (x2 - bend) + " " + y2 + " " + (x2 - 6) + " " + y2 + '" fill="none" stroke="#8c959f" stroke-width="1.2" marker-end="url(#lp-arrow)"/>');
        });
      });
    });
    units.forEach(function(unit) {
      var g = geometry.get(unit);
      var node = byId[unit.members[0]].node;
      var failed = node.present === "changed" || node.present === "mismatch" || unit.members.some(function(id) {
        return byId[id].node.failure;
      });
      var kind = node.present && node.present !== "unchanged" ? "other" : node.kind;
      var stroke = failed ? "#cf222e" : STROKE[kind] || STROKE.other;
      var fill = failed ? "#ffebe9" : FILL[kind] || FILL.other;
      var cx = g.x + g.w / 2;
      if (unit.members.length > 1) {
        parts.push('<rect x="' + (g.x + 4) + '" y="' + (g.y - 4) + '" width="' + g.w + '" height="' + g.h + '" rx="6" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1"/>');
      }
      parts.push('<rect x="' + g.x + '" y="' + g.y + '" width="' + g.w + '" height="' + g.h + '" rx="6" fill="' + fill + '" stroke="' + stroke + '" stroke-width="' + (node.kind === "claim" ? 2 : 1.2) + '"/>');
      var ty = g.y + g.top + PAD + 12;
      parts.push('<text x="' + cx + '" y="' + ty + '" font-size="' + TITLE_PX + '" font-weight="600" text-anchor="middle" fill="#1f2328">' + escapeXml(g.text.title) + "</text>");
      parts.push('<text x="' + cx + '" y="' + (ty + LINE_H) + '" font-size="' + LINE_PX + '" text-anchor="middle" fill="#57606a">' + escapeXml(g.text.kind) + "</text>");
      g.text.rest.forEach(function(line, i) {
        parts.push('<text x="' + cx + '" y="' + (ty + LINE_H * (i + 2)) + '" font-size="' + LINE_PX + '" text-anchor="middle" fill="#1f2328">' + escapeXml(line) + "</text>");
      });
    });
    return '<svg xmlns="http://www.w3.org/2000/svg" width="' + placed.width + '" height="' + placed.height + '" viewBox="0 0 ' + placed.width + " " + placed.height + '" font-family="system-ui, -apple-system, Segoe UI, sans-serif"><defs><marker id="lp-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0 L8 4 L0 8 z" fill="#8c959f"/></marker></defs><rect width="100%" height="100%" fill="#ffffff"/>' + parts.join("") + "</svg>";
  }
  function layout(graph) {
    var nodes = (graph && Array.isArray(graph.nodes) ? graph.nodes : []).filter(function(n) {
      return n && typeof n.id === "string";
    });
    if (!nodes.length) return null;
    var byId = {};
    nodes.forEach(function(n, i) {
      byId[n.id] = { node: n, index: i, preds: [], succs: [] };
    });
    (graph.edges || []).forEach(function(e) {
      if (!e || !byId[e.source] || !byId[e.target] || e.source === e.target) return;
      byId[e.source].succs.push(e.target);
      byId[e.target].preds.push(e.source);
    });
    var units = unitsOf(nodes, byId);
    var placed = place(columnsOf(units, byId), byId);
    var drawingNodes = [];
    var stacks = [];
    units.forEach(function(unit) {
      var g = placed.geometry.get(unit);
      var box = [g.x, g.y, g.w, g.h];
      if (unit.members.length > 1) stacks.push({ id: unit.id, box, members: unit.members.slice() });
      unit.members.forEach(function(id) {
        var info = byId[id];
        var entry = { id, index: info.index, box, label: nodeLabel(info.node) };
        if (unit.members.length > 1) {
          entry.stack = unit.id;
          entry.text = nodeText(info.node);
          entry.hash = nodeHash(info.node);
        }
        drawingNodes.push(entry);
      });
    });
    return {
      src: "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgOf(units, byId, placed)),
      width: placed.width,
      height: placed.height,
      engine: "live-paper layout",
      nodes: drawingNodes,
      stacks
    };
  }
  window.LivePaperGraphFigure = Object.assign(
    window.LivePaperGraphFigure || {},
    { layout, groupSiblings }
  );
})();

// src/scitex_live_paper/_django/static/live_paper/js/evidence-graph.js
var graphSequence = 0;
function el6(tag, className, text2) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text2 !== void 0 && text2 !== null) node.textContent = text2;
  return node;
}
function previewButton(label, action) {
  const button = el6("button", null, label);
  button.type = "button";
  button.addEventListener("click", action);
  return button;
}
var graphLayouts = /* @__PURE__ */ new Map();
var maxLayouts = 32;
function invalidateEvidenceGraphs() {
  graphLayouts.clear();
}
function cachedLayout(hash, render) {
  const hit = graphLayouts.get(hash);
  if (hit) {
    graphLayouts.delete(hash);
    graphLayouts.set(hash, hit);
    return hit;
  }
  const rendered = Promise.resolve().then(render).catch((error) => {
    if (graphLayouts.get(hash) === rendered) graphLayouts.delete(hash);
    throw error;
  });
  graphLayouts.set(hash, rendered);
  if (graphLayouts.size > maxLayouts) graphLayouts.delete(graphLayouts.keys().next().value);
  return rendered;
}
var mermaidLoading = null;
function loadMermaid(doc = document) {
  if (window.mermaid) return Promise.resolve(window.mermaid);
  const src = doc.getElementById("live-paper-root")?.dataset.mermaidSrc;
  if (!src) return Promise.resolve(null);
  mermaidLoading ??= new Promise((resolve) => {
    const script = doc.createElement("script");
    script.src = src;
    script.onload = () => resolve(window.mermaid ?? null);
    script.onerror = () => {
      mermaidLoading = null;
      script.remove();
      resolve(null);
    };
    doc.head.append(script);
  });
  return mermaidLoading;
}
var nodeKinds = {
  source: "Source",
  input: "Input",
  processing: "Processing",
  output: "Output",
  claim: "Claim"
};
function labelNode(node, kind, label) {
  if (!Object.hasOwn(nodeKinds, kind)) return;
  node.dataset.graphKind = kind;
  node.setAttribute("aria-label", t(nodeKinds[kind]) + (label ? ": " + label : ""));
}
function navigateClaim(node, claimId) {
  node.dispatchEvent(new CustomEvent("live-paper:claim", {
    bubbles: true,
    detail: { id: claimId, navigate: true }
  }));
}
function bindBundleNavigation(wrap, navigation2) {
  for (const node of wrap.querySelectorAll("svg g.node[id]")) {
    const id = /^flowchart-(.+)-\d+$/.exec(node.id)?.[1];
    if (!id || !Object.hasOwn(navigation2, id)) continue;
    const target = navigation2[id];
    const spans = [...node.querySelectorAll(".label tspan")];
    const label = spans.map((span) => span.textContent.trim()).join(" ") || node.querySelector(".label text")?.textContent.trim();
    labelNode(node, target.kind, label);
    node.setAttribute("role", target.claim_id ? "button" : "img");
    if (!target.claim_id) continue;
    node.setAttribute("tabindex", "0");
    const activate = () => navigateClaim(node, target.claim_id);
    node.addEventListener("click", activate);
    node.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      if (!event.repeat) activate();
    });
  }
}
async function bundleGraph(body) {
  const mermaid = await loadMermaid();
  if (!mermaid) return el6("pre", "lp-claim-dag-source", body.mermaid);
  const render = () => {
    mermaid.initialize?.({
      startOnLoad: false,
      securityLevel: "strict",
      htmlLabels: false,
      flowchart: { htmlLabels: false }
    });
    return mermaid.render("lp-dag-" + ++graphSequence, body.mermaid);
  };
  const { svg } = body.graph_sha256 ? await cachedLayout(body.graph_sha256, render) : await render();
  const wrap = el6("div", "lp-claim-dag-svg");
  wrap.innerHTML = svg;
  if (body.navigation) bindBundleNavigation(wrap, body.navigation);
  return wrap;
}
async function renderDagPane(dagBox, claimId, apiBase, options = {}) {
  const { signal, selectReference, requireClaim, onReferences } = options;
  let body;
  try {
    const selector = new URLSearchParams({ claim_id: claimId });
    const url = withBundleContext(apiBase + "dag?" + selector);
    const res = await fetch(url, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal
    });
    if (!res.ok) throw await requestError(res, dagBox);
    body = await res.json().catch(() => ({}));
    if (requireClaim && body.scope !== "claim") throw new Error(t("No retrieval graph is recorded for this citation."));
  } catch (err) {
    if (signal?.aborted) return;
    showRequestError(dagBox, err, () => {
      dagBox.replaceChildren(el6("p", "lp-claim-dag-loading", t("Loading evidence graph\u2026")));
      void renderDagPane(dagBox, claimId, apiBase, options);
    }, "lp-claim-dag-empty");
    return;
  }
  if (signal?.aborted) return;
  const claimScope = body.scope === "claim";
  if (!claimScope && !body.mermaid) {
    dagBox.replaceChildren(el6("p", "lp-claim-dag-empty", "DAG unavailable (empty)."));
    return;
  }
  try {
    let wrap;
    let buttons = [];
    const chain = claimScope ? buildChain(body, { stateKey: claimId }) : null;
    if (chain) {
      wrap = el6("div", "lp-claim-chain");
      wrap.append(chain.root);
      buttons = chain.buttons;
      if (body.drawing?.src) {
        const drawing = el6("img", "lp-graph-image");
        drawing.hidden = true;
        drawing.alt = "";
        drawing.src = body.drawing.src;
        wrap.append(drawing);
      }
      if (Number(chain.root.dataset.stacks) > 0) {
        const all = (expanded) => chain.root.dispatchEvent(
          new CustomEvent("lp-graph-stacks", { detail: { expanded } })
        );
        bindGraphMenu(wrap, [
          { label: t("Expand all stacks"), run: () => all(true) },
          { label: t("Collapse all"), run: () => all(false) }
        ], signal);
      }
    } else if (claimScope && body.drawing) {
      const figure = window.LivePaperGraphFigure.build(body.drawing, {
        alt: "Evidence graph of claim " + claimId,
        stateKey: claimId
        // open stacks stay open when the pane draws this graph again
      });
      wrap = el6("div", "lp-claim-dag-svg");
      wrap.append(figure.root);
      buttons = figure.buttons;
    } else if (claimScope) {
      wrap = el6(
        "p",
        "lp-claim-dag-empty",
        t("No drawing of this graph is available; its sources are listed below.")
      );
    } else {
      wrap = await bundleGraph(body);
    }
    if (signal?.aborted) return;
    const heading = el6("h3", "lp-claim-graph-title", t(claimScope ? "Evidence graph" : "Bundle graph"));
    if (body.provider) heading.title = t("Drawn by the evidence provider {name}", { name: body.provider });
    wrap.dataset.evidenceState = body.state || "";
    dagBox.replaceChildren(heading, wrap);
    if (wrap.classList.contains("lp-claim-dag-svg")) dagBox.append(graphControls(wrap, signal, t));
    if (claimScope) {
      let updateGraphLink = function() {
        const theme = document.documentElement.dataset.theme;
        if (theme === "light" || theme === "dark") graphPage.searchParams.set("theme", theme);
        else graphPage.searchParams.delete("theme");
        link2.href = withBundleContext(graphPage.href);
      };
      const graphPage = new URL("../graph.html", new URL(apiBase, location.href));
      graphPage.searchParams.set("claim_id", claimId);
      const link2 = el6("a", "lp-claim-graph-link", t("Open full evidence graph"));
      updateGraphLink();
      link2.addEventListener("click", updateGraphLink);
      dagBox.append(link2);
      bindReferences(dagBox, buttons, body.references, selectReference, body.claim_id, Boolean(chain));
      for (const button of buttons) {
        const id = button.dataset.nodeId;
        if (Object.hasOwn(body.navigation || {}, id)) {
          button.dataset.graphKind = body.navigation[id].kind;
        }
        if (body.claim_id) button.addEventListener("click", () => navigateClaim(button, body.claim_id));
      }
      const claimNode = buttons.find((button) => button.dataset.graphKind === "claim");
      if (claimNode) {
        claimNode.dataset.graphFocus = "";
        requestAnimationFrame(() => wrap.dispatchEvent(new Event("lp-graph-focus")));
      }
      onReferences?.(body.references);
    }
  } catch (err) {
    if (signal?.aborted) return;
    dagBox.replaceChildren(el6(
      "p",
      "lp-claim-dag-empty",
      "DAG render failed (" + String(err && err.message || err) + ")."
    ));
  }
}
function bindReferences(dagBox, buttons, references, selectReference, claimId, listed = false) {
  if (!Array.isArray(references) || !references.length) return;
  const entries = references.map((reference) => ({
    reference,
    node: buttons.find((button) => button.dataset.nodeIndex === String(reference.index))
  }));
  let activeReference;
  let pinnedReference = false;
  let hoverTimer;
  const fallback = !listed && (entries.length > 6 || entries.some(({ node }) => !node));
  const list = fallback ? el6("ul", "lp-claim-references") : null;
  function activate(entry, pin = false) {
    if (pinnedReference && !pin) return;
    if (pin) pinnedReference = true;
    const { reference, node } = entry;
    if (activeReference === reference.id) return;
    activeReference = reference.id;
    for (const other of entries) {
      const selected = other === entry;
      other.node?.setAttribute("aria-pressed", String(selected));
      other.node?.classList.toggle("lp-source-highlight", selected);
      other.button?.setAttribute("aria-pressed", String(selected));
    }
    if (selectReference) selectReference(reference);
    else node?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  for (const entry of entries) {
    const { reference, node } = entry;
    const role = { input: "Input", output: "Output", process: "Run" }[reference.kind];
    const label = (role ? role + " " : "") + (reference.script_file || reference.label);
    const select = () => activate(entry, true);
    const preview = () => activate(entry);
    node?.addEventListener("click", select);
    if (list) {
      const item = el6("li");
      entry.button = previewButton(label, () => {
        select();
        if (claimId) navigateClaim(entry.button, claimId);
      });
      entry.button.setAttribute("aria-pressed", "false");
      item.append(entry.button);
      list.append(item);
    }
    if (!selectReference) continue;
    for (const control of [node, entry.button].filter(Boolean)) {
      control.addEventListener("pointerenter", () => {
        clearTimeout(hoverTimer);
        hoverTimer = setTimeout(() => {
          if (control.isConnected) preview();
        }, 80);
      });
      control.addEventListener("pointerleave", () => clearTimeout(hoverTimer));
      control.addEventListener("focus", preview);
    }
  }
  if (list) {
    const details = el6("details");
    if (!buttons.length) details.open = true;
    details.append(el6("summary", null, "Browse sources"), list);
    dagBox.append(details);
  }
}

// src/scitex_live_paper/_django/static/live_paper/js/citation-source.js
function el7(tag, className, text2) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text2 !== void 0 && text2 !== null) node.textContent = text2;
  return node;
}
function externalLink(href, text2, className) {
  try {
    const url = new URL(href);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    const link2 = el7("a", className, text2);
    link2.href = url.href;
    link2.target = "_blank";
    link2.rel = "noopener noreferrer";
    return link2;
  } catch {
    return null;
  }
}
var MATCH_TEXT = { true: "match", false: "differs" };
var FIELD_NAMES = { title: "Title", authors: "First author", year: "Year" };
function citationSourceElement(item, meanings = {}, { compact = false } = {}) {
  const box = el7("div", "lp-citation-source");
  const badge = el7("p", "lp-citation-status");
  badge.dataset.status = item.status;
  badge.append(el7("strong", "", t(item.status)));
  const meaning = meanings[item.status];
  if (meaning) badge.append(" \u2014 " + meaning);
  box.append(badge);
  if (item.reference) box.append(el7("p", "lp-citation-reference", item.reference));
  if (item.doi) {
    const doi = el7("p", "lp-citation-doi", "DOI ");
    doi.append(externalLink(item.link || "https://doi.org/" + item.doi, item.doi, "lp-citation-doi-link") ?? document.createTextNode(item.doi));
    box.append(doi);
  }
  if (item.reason) box.append(el7("p", "lp-citation-reason", item.reason));
  if (compact) return box;
  if (item.fields?.length) {
    const table = el7("table", "lp-citation-fields");
    table.setAttribute("aria-label", t("Entry compared with the resolved record"));
    const head = el7("tr");
    for (const name of ["Field", "In the bibliography", "In the resolved record", ""]) head.append(el7("th", "", name && t(name)));
    table.append(el7("thead"));
    table.tHead.append(head);
    const body = el7("tbody");
    for (const field of item.fields) {
      const row = el7("tr");
      row.dataset.match = String(field.match);
      row.append(
        el7("th", "", t(FIELD_NAMES[field.field] ?? field.field)),
        el7("td", "", field.entry ?? "\u2014"),
        el7("td", "", field.source ?? "\u2014")
      );
      const verdict = el7("td", "lp-citation-match", t(MATCH_TEXT[field.match] ?? "not compared"));
      if (field.note) verdict.title = field.note;
      row.append(verdict);
      body.append(row);
    }
    table.append(body);
    box.append(table);
  }
  const facts = [];
  if (item.resolver) facts.push(t("Looked up in {name}", { name: item.resolver }));
  if (item.checked_at) facts.push(t("checked {when}", { when: localStamp(item.checked_at) }));
  if (facts.length) box.append(el7("p", "lp-citation-facts", facts.join(", ")));
  const entry = [];
  if (item.bib_file) entry.push(t("Entry in {file}", { file: item.bib_file }));
  if (item.file_path) entry.push(t("cited in {file}", { file: item.file_path + (item.line_number ? ":" + item.line_number : "") }));
  if (entry.length) box.append(el7("p", "lp-citation-facts", entry.join(" \xB7 ")));
  if (item.bib_entry_sha256) {
    const hash = el7("p", "lp-citation-facts", "SHA-256 ");
    hash.append(displayHash(item.bib_entry_sha256));
    box.append(hash);
  }
  return box;
}

// src/scitex_live_paper/_django/static/live_paper/js/claims-in-text.js
function isGone(claim) {
  return claim?.in_text === false;
}
function claimsInText(claims) {
  return (claims ?? []).filter((claim) => !isGone(claim));
}
function numbersInText(claimsPayload) {
  return Array.isArray(claimsPayload?.claims) ? claimsInText(claimsPayload.claims).length : null;
}
function counted(n, one, many) {
  return t(n === 1 ? one : many, { n });
}
function goneList(claims) {
  const details = document.createElement("details");
  details.className = "lp-claims-gone";
  details.dataset.count = String(claims.length);
  const summary = document.createElement("summary");
  summary.textContent = counted(
    claims.length,
    "{n} registered claim is not in this version of the text (not counted)",
    "{n} registered claims are not in this version of the text (not counted)"
  );
  const list = document.createElement("ul");
  for (const claim of claims) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.claimId = claim.claim_id;
    const value = displayValue(claim.claim_value, claim.label) || claimText(claim) || claim.claim_id;
    const about = withoutTags(claim.label);
    button.textContent = about && about !== value ? `${value} \xB7 ${about}` : value;
    button.addEventListener("click", () => button.dispatchEvent(new CustomEvent(
      "live-paper:claim",
      { bubbles: true, detail: { id: claim.claim_id } }
    )));
    item.append(button);
    list.append(item);
  }
  details.append(summary, list);
  return details;
}
function inTextNotes(claims) {
  const gone = (claims ?? []).filter(isGone);
  const unknown = (claims ?? []).filter((claim) => claim?.in_text === null).length;
  const notes = [];
  if (gone.length) notes.push(goneList(gone));
  if (unknown) {
    const line = document.createElement("p");
    line.className = "lp-claims-unplaced";
    line.dataset.count = String(unknown);
    line.textContent = counted(
      unknown,
      "It could not be checked whether {n} claim stands in this version of the text.",
      "It could not be checked whether {n} claims stand in this version of the text."
    );
    notes.push(line);
  }
  if (!notes.length) return null;
  const box = document.createElement("div");
  box.className = "lp-in-text-notes";
  box.append(...notes);
  return box;
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-details.js
var detailRequests = /* @__PURE__ */ new WeakMap();
function el8(tag, className, text2) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text2 !== void 0 && text2 !== null) node.textContent = text2;
  return node;
}
function whereText(claim, entry) {
  if (isGone(claim)) return null;
  if (claim.figure || claim.figure_id || claim.extras?.figure_id) return null;
  const location2 = entry?.location;
  const file = location2?.file ?? claim.file_path;
  const line = location2?.file ? location2.line : claim.line_number;
  if (!file) return null;
  const name = String(file).split("/").filter(Boolean).pop();
  return line != null ? t("{file}, line {n}", { file: name, n: line }) : name;
}
function renderClaimDetail(sidebarEl, claim, apiBase, { refresh = false, evidence, documents = false } = {}) {
  const selection = sidebarEl.querySelector("#lp-selection-panel");
  sidebarEl.querySelector("#lp-selection-tab").click();
  const active = selection.querySelector(".lp-claim-detail");
  if (!refresh && active?.dataset.claimId === claim.claim_id) return active;
  removeClaimDetail(sidebarEl);
  const pane = el8("div", "lp-claim-detail");
  pane.dataset.claimId = claim.claim_id;
  pane.setAttribute("role", "region");
  pane.setAttribute("aria-label", t("Claim detail"));
  const gone = isGone(claim);
  const entry = gone ? null : evidence?.entry;
  const figureId = claim.figure_id ?? claim.extras?.figure_id;
  const figureClaim = Boolean(claim.figure?.label);
  const stated = figureClaim ? null : displayValue(claim.claim_value, claim.label);
  const value = el8(
    "p",
    "lp-claim-detail-value",
    stated || claimText(claim) || claim.file_path || "(no value)"
  );
  const severalPages = !gone && claimDocuments(claim).some((document2) => claimPages(claim, document2).length > 1);
  const where = severalPages ? null : whereText(claim, entry);
  if (where) value.append(el8("span", "lp-claim-detail-where", " \u2014 " + where));
  pane.appendChild(value);
  const placement = documents || severalPages ? placementText(claim) : null;
  if (gone) {
    pane.append(el8("p", "lp-claim-detail-gone", t("Registered, but not in this version of the text")));
  } else if (documents || severalPages) {
    const line = el8("p", "lp-claim-detail-document", t(placement ? "Printed in: {places}" : "Not marked in the PDFs", { places: placement }));
    line.dataset.documents = claimDocuments(claim).join(" ");
    pane.appendChild(line);
  }
  const description = figureClaim ? null : withoutTags(claim.label);
  if (description && description !== stated) {
    const line = el8("p", "lp-claim-detail-description", description);
    line.title = description;
    pane.appendChild(line);
  }
  const more = el8("details", "lp-claim-more");
  more.append(el8("summary", null, t("Details")));
  const header = el8("p", "lp-claim-detail-header");
  header.append(t("Claim") + " ", el8("code", "lp-claim-detail-id", claim.claim_id || "(no id)"));
  more.append(header);
  if (typeof claim.label === "string" && claim.label.trim() && claim.label.trim() !== description) {
    more.append(el8("p", "lp-claim-detail-label", claim.label.trim()));
  }
  const holds = presentGroup(claim) === "verified";
  if (!gone) pane.append(presentElement(claim, sidebarEl));
  if (entry) {
    const links2 = claim.source_file === entry.source?.file ? claim.links?.source_file : void 0;
    renderEvidenceSummary(pane, entry, { ...evidence, sourceLinks: links2, figure: claim.figure, scope: holds ? scopeText(claim, entry) : null, holds, more });
  } else if (!gone) {
    const status = el8("p", "lp-claim-detail-status", t("When the paper was made: {verdict}", { verdict: t(`status:${claim.status || "registered"}`).replace(/^status:/, "") }));
    status.dataset.status = claim.status || "registered";
    pane.appendChild(status);
  }
  if (isAuthorInterpretation(claim, entry)) {
    pane.append(el8("p", "lp-claim-detail-status", t("Author interpretation")));
  }
  const sourcePage = sourcePageElement(pane.ownerDocument, claim.source_page);
  if (sourcePage) pane.append(sourcePage);
  const controller = new AbortController();
  detailRequests.set(pane, controller);
  renderEvidenceDetails(pane, claim, apiBase, controller.signal);
  if (figureId) pane.append(claimFigure(claim, String(figureId), apiBase, controller.signal));
  more.append(el8("h4", null, t("Claim provenance")));
  const prov = el8("ul", "lp-claim-detail-provenance");
  const links = claim.links || {};
  const rows = [
    ["source", claim.source_file, links.source_file],
    ["script", claim.producing_script],
    ["hash", claim.source_hash],
    ["session", claim.source_session],
    ["location", gone ? null : claim.file_path && claim.line_number != null ? claim.file_path + ":" + claim.line_number : claim.file_path, links.file_path]
  ];
  for (const [label, value2, fileLinks] of rows) {
    if (!value2) continue;
    const item = el8("li");
    item.appendChild(el8("span", "lp-claim-detail-prov-label", t(label + ": ")));
    item.appendChild(label === "hash" ? displayHash(value2) : fileNameElement(document, value2, fileLinks));
    prov.appendChild(item);
  }
  if (figureId) {
    const item = el8("li");
    item.appendChild(el8("span", "lp-claim-detail-prov-label", t("figure: ")));
    const show2 = el8("button", "lp-claim-figure-link", String(figureId));
    show2.type = "button";
    show2.addEventListener("click", () => show2.dispatchEvent(new CustomEvent(
      "live-paper:evidence-request",
      { bubbles: true, detail: { port: "figure", target: String(figureId) } }
    )));
    item.appendChild(show2);
    prov.appendChild(item);
  }
  if (prov.childElementCount) more.append(prov);
  else more.lastElementChild.remove();
  if (entry) renderGraphNodes(more, entry);
  pane.append(more);
  pane.ownerDocument.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !event.defaultPrevented && !selection.hidden) closeClaimDetail(sidebarEl);
  }, { signal: controller.signal });
  selection.append(pane);
  sidebarEl.scrollTop = 0;
  return pane;
}
function claimFigure(claim, figureId, apiBase, signal) {
  const box = el8("figure", "lp-claim-figure");
  box.dataset.figureId = figureId;
  box.setAttribute("aria-busy", "true");
  box.append(el8("p", "lp-claim-figure-loading", t("Loading figure\u2026")));
  fetchPortFragment(apiBase, "figure", figureId, { signal }).then((fragment) => {
    if (signal.aborted) return;
    box.replaceChildren();
    const name = figureName(claim.figure);
    if (name) box.append(el8("figcaption", "lp-claim-figure-name", name));
    const image = appendFragment(box, fragment);
    image.tabIndex = 0;
    image.setAttribute("role", "button");
    image.setAttribute("aria-label", t("Open {name} with its provenance", { name: name || t("the figure") }));
    const open = () => image.dispatchEvent(new CustomEvent(
      "live-paper:evidence-request",
      { bubbles: true, detail: { port: "figure", target: figureId } }
    ));
    image.addEventListener("click", open);
    image.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      open();
    });
  }).catch((error) => {
    if (signal.aborted) return;
    box.replaceChildren(el8(
      "p",
      "lp-claim-figure-error",
      t("Figure unavailable: {reason}", { reason: error.message || t("the figure port did not answer") })
    ));
  }).finally(() => box.removeAttribute("aria-busy"));
  return box;
}
function renderCitationDetail(sidebar, key, citation, apiBase, goToReference, meanings) {
  delete sidebar.dataset.pinnedClaim;
  removeClaimDetail(sidebar);
  sidebar.querySelector("#lp-selection-tab").click();
  const pane = el8("div", "lp-claim-detail");
  pane.setAttribute("role", "region");
  pane.setAttribute("aria-label", t("Citation evidence"));
  pane.dataset.citationKey = key;
  pane.append(el8("h3", "lp-evidence-preview-title", key));
  if (citation.citation_claim) {
    pane.append(citationSourceElement(citation.citation_claim, meanings));
    if (goToReference) {
      const jump = el8("button", "stx-button", t("Go to bibliography entry"));
      jump.type = "button";
      jump.addEventListener("click", goToReference);
      pane.append(jump);
    }
    const close2 = el8("button", "stx-button", t("Close"));
    close2.type = "button";
    close2.addEventListener("click", () => closeClaimDetail(sidebar));
    pane.append(close2);
    sidebar.querySelector("#lp-selection-panel").append(pane);
    sidebar.scrollTop = 0;
    return pane;
  }
  const badge = el8("p", "lp-citation-status", t("Provider status") + " \xB7 " + t(citation.status));
  badge.dataset.status = citation.status;
  pane.append(badge);
  if (citation.reason) pane.append(el8("p", "", citation.reason));
  if (citation.resolver_source) pane.append(el8("p", "", "Scholar provider \xB7 " + citation.resolver_source));
  if (citation.provenance) pane.append(el8("p", "", citation.provenance));
  if (citation.doi) pane.append(el8("p", "", "DOI \xB7 " + citation.doi));
  if (citation.link) {
    try {
      const url = new URL(citation.link);
      if (url.protocol === "https:" || url.protocol === "http:") {
        const source = el8("a", "stx-button", t("Open source"));
        source.href = url.href;
        source.target = "_blank";
        source.rel = "noopener noreferrer";
        pane.append(source);
      }
    } catch {
    }
  }
  if (goToReference) {
    const jump = el8("button", "stx-button", t("Go to bibliography entry"));
    jump.type = "button";
    jump.addEventListener("click", goToReference);
    pane.append(jump);
  }
  if (citation.claim_id) {
    const controller = new AbortController();
    detailRequests.set(pane, controller);
    renderEvidenceDetails(pane, { claim_id: citation.claim_id }, apiBase, controller.signal, true);
  } else {
    pane.append(el8("p", "lp-claim-dag-empty", t("No retrieval graph is recorded for this citation.")));
  }
  const close = el8("button", "stx-button", t("Close"));
  close.type = "button";
  close.addEventListener("click", () => closeClaimDetail(sidebar));
  pane.append(close);
  sidebar.querySelector("#lp-selection-panel").append(pane);
  sidebar.scrollTop = 0;
}
function removeClaimDetail(sidebarEl) {
  const open = sidebarEl.querySelector("#lp-selection-panel > .lp-claim-detail");
  if (open) {
    detailRequests.get(open)?.abort();
    open.remove();
  }
}
function closeClaimDetail(sidebarEl) {
  delete sidebarEl.dataset.pinnedClaim;
  removeClaimDetail(sidebarEl);
  sidebarEl.querySelector("#lp-all-claims-tab").click();
}
function renderNumberSource(panel, claim) {
  const title = displayValue(claim.claim_value, claim.label) || claimText(claim) || claim.claim_id;
  panel.append(el8("h2", "lp-evidence-preview-title", title));
  const sourcePage = sourcePageElement(panel.ownerDocument, claim.source_page);
  if (sourcePage) panel.append(sourcePage);
  const file = claim.source_file || claim.producing_script;
  if (file) {
    const line = el8("p");
    line.append(fileNameElement(panel.ownerDocument, file, claim.source_file ? claim.links?.source_file : undefined));
    panel.append(line);
  } else if (!sourcePage) {
    panel.append(el8("p", "", t("No provenance links.")));
  }
}

function renderEvidencePreview(panel, claim, apiBase, signal) {
  panel.append(el8("h2", "lp-evidence-preview-title", claimText(claim) ?? claim.claim_id));
  renderEvidenceDetails(panel, claim, apiBase, signal);
}
function renderEvidenceDetails(panel, claim, apiBase, signal, requireClaim = false) {
  const graph = el8("div", "lp-claim-dag");
  graph.append(el8("p", "lp-claim-dag-loading", t("Loading evidence graph\u2026")));
  panel.append(graph);
  const preview = el8("div", "lp-source-preview");
  preview.setAttribute("aria-live", "polite");
  preview.hidden = true;
  panel.append(preview);
  const requests = /* @__PURE__ */ new WeakMap();
  let references = [];
  const statistics = claim.claim_type === "statistic" && el8("div", "lp-statistics-selection");
  if (statistics) panel.insertBefore(statistics, graph);
  renderDagPane(graph, claim.claim_id, apiBase, {
    signal,
    selectReference: (reference) => load(reference),
    onReferences(nodes) {
      references = nodes || [];
      if (statistics) {
        const source = references.find((node) => node.label === claim.source_file);
        if (source) load(source, { destination: statistics });
      }
    },
    requireClaim
  });
  function previewUrl(reference, member) {
    const url = new URL("../preview.json", new URL(apiBase, location.href));
    url.searchParams.set("claim_id", claim.claim_id);
    url.searchParams.set("node_id", reference.node_id);
    if (member !== void 0) url.searchParams.set("member", member);
    return withBundleContext(url.href);
  }
  function loadPlot(file, name, target, title, checksum, requestSignal) {
    if (typeof file !== "string" || !/^[\w.-]+\.(png|jpe?g)$/i.test(name)) return;
    const path = file.slice(0, file.lastIndexOf("/") + 1) + name;
    const reference = references.find((item) => item.label === path);
    if (!reference) return;
    fetch(previewUrl(reference), { signal: requestSignal }).then(async (response) => {
      if (!response.ok) return;
      const image = await response.json();
      if (image.kind !== "image" || requestSignal.aborted) return;
      const recorded = image.hash?.replace(/^sha256:/i, "").toLowerCase();
      if (typeof checksum === "string" && (!recorded || !checksum.startsWith(recorded))) return;
      renderSourceContent(target, { ...image, file: title || name });
    }).catch(() => {
    });
  }
  function load(reference, { member, destination = preview } = {}) {
    requests.get(destination)?.abort();
    const current = new AbortController();
    requests.set(destination, current);
    const requestSignal = AbortSignal.any([signal, current.signal]);
    destination.hidden = false;
    destination.replaceChildren(el8("p", null, t("Loading evidence\u2026")));
    fetch(previewUrl(reference, member), {
      signal: requestSignal,
      headers: { Accept: "application/json" }
    }).then(async (response) => {
      const raw = await response.text();
      let result = null;
      try {
        result = JSON.parse(raw);
      } catch {
      }
      if (current.signal.aborted || signal.aborted) return;
      if (!response.ok || !result) {
        const error = failure(response.status, result, destination);
        destination.replaceChildren(
          el8("code", null, reference.script_file || reference.label),
          el8("p", "lp-request-error", error.message)
        );
        if (error.retry) {
          destination.append(previewButton(
            retryLabel(destination),
            () => load(reference, { member, destination })
          ));
        }
        appendSourceLinks(destination, result?.links, { current: true });
        return;
      }
      if (result.kind === "statistics") {
        destination.replaceChildren();
        renderStatistics(
          destination,
          result.statistics,
          (name, target, title, checksum) => {
            if (!result.member) loadPlot(result.file, name, target, title, checksum, requestSignal);
          }
        );
        appendSourceLinks(destination, result.links);
        if (result.member) {
          destination.append(previewButton(t("Archive contents"), () => load(reference)));
        }
        return;
      }
      destination.replaceChildren(
        el8("code", null, result.file),
        el8("span", "lp-source-preview-status", result.truncated ? t("Matches recorded hash \xB7 excerpt") : t("Matches recorded hash"))
      );
      if (result.encoding) {
        const name = { cp932: "Shift_JIS (cp932)", euc_jp: "EUC-JP" }[result.encoding] ?? result.encoding;
        destination.append(el8("span", "lp-source-preview-status", t("Text encoding: {name}", { name })));
      }
      appendSourceLinks(destination, result.links);
      if (result.member) {
        const back = previewButton(t("Archive contents"), () => load(reference));
        destination.append(el8("p", null, result.member), back);
      }
      renderSourceContent(destination, result, (options) => load(reference, { ...options, destination }));
    }).catch((error) => {
      if (!current.signal.aborted && !signal.aborted) {
        destination.replaceChildren(
          el8("code", null, reference.script_file || reference.label),
          el8("p", null, error.message || t("File preview unavailable."))
        );
      }
    });
  }
}
function appendSourceLinks(preview, links, { current = false } = {}) {
  const actions = el8("div", "lp-source-actions");
  const choices = [
    [links?.file, current ? t("Open current file") : t("Open file")],
    [links?.folder, t("Open containing folder")]
  ];
  for (const [link2, label] of choices) {
    const url = hostUrl(link2);
    if (!url) continue;
    const action = el8("a", "stx-button", label);
    action.href = url;
    action.target = "_blank";
    action.rel = "noopener";
    actions.append(action);
  }
  if (actions.childElementCount) preview.append(actions);
}
function renderSourceContent(panel, result, load) {
  if (result.kind === "image") {
    const image = el8("img");
    image.src = `data:${result.media_type};base64,${result.data}`;
    image.alt = result.file;
    if (result.page) {
      const place = `${t("Page")} ${result.page} / ${result.page_count}`;
      image.alt = `${result.file}, ${place}`;
      panel.append(el8("p", "lp-source-page", place));
      if (result.text_layer === false) {
        panel.append(el8(
          "p",
          "lp-source-page-note",
          t("This page is an image. The file is unchanged; compare the number yourself.")
        ));
      }
      const button = el8("button", "lp-source-page-image");
      button.type = "button";
      const zoom = (on) => {
        button.setAttribute("aria-pressed", String(on));
        button.title = on ? t("Fit page to width") : t("Enlarge page");
      };
      button.addEventListener("click", () => zoom(button.getAttribute("aria-pressed") !== "true"));
      zoom(false);
      button.append(image);
      const frame = el8("div", "lp-source-page-frame");
      frame.append(button);
      panel.append(frame);
      return;
    }
    panel.append(image);
  } else if (result.kind === "text") {
    const code = el8("code", result.language ? "language-" + result.language : "nohighlight", result.text);
    const block = el8("pre");
    block.append(code);
    panel.append(block);
    if (result.language) window.hljs?.highlightElement(code);
  } else if (result.kind === "archive") {
    const list = el8("ul", "lp-archive-preview");
    for (const item of result.members) {
      const row = el8("li");
      row.append(previewButton(item.name, () => load({ member: item.id })));
      list.append(row);
    }
    panel.append(el8("p", null, t("First archive entries")), list);
  } else if (result.kind === "metadata") {
    const size = result.size.toLocaleString();
    const identity = el8("details");
    identity.append(el8("summary", null, t("Recorded hash")), displayHash(result.hash));
    panel.append(el8("p", null, `${result.description} \xB7 ${size} bytes`), identity);
  }
}

// src/scitex_live_paper/_django/static/live_paper/js/reverify-all.js
function renderReverifyAllButton(apiBase, pinnedCommit) {
  const wrap = document.createElement("div");
  wrap.className = "lp-claims-toolbar";
  const btn = document.createElement("button");
  btn.className = "lp-claims-reverify-all";
  btn.type = "button";
  btn.textContent = t("Re-verify all");
  btn.addEventListener("click", function() {
    void reverifyAllClaims(btn, pinnedCommit, apiBase);
  });
  wrap.appendChild(btn);
  return wrap;
}
async function reverifyAllClaims(btn, pinnedCommit, apiBase) {
  btn.disabled = true;
  const originalLabel = btn.textContent;
  btn.textContent = t("Verifying\u2026");
  document.querySelectorAll(".lp-claim").forEach(function(row) {
    row.dataset.status = "verifying";
    const badge = row.querySelector(".lp-claim-status");
    if (badge) {
      badge.dataset.status = "verifying";
      badge.textContent = "verifying";
    }
    const perBtn = row.querySelector(".lp-claim-reverify");
    if (perBtn) perBtn.disabled = true;
  });
  try {
    const body = {};
    if (pinnedCommit) body.pinned_commit = pinnedCommit;
    const res = await fetch(withBundleContext(apiBase + "claims/verify"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const payload = await res.json();
    if (res.status !== 200 || !payload || !Array.isArray(payload.results)) {
      console.error("[live-paper] re-verify-all unexpected response", res.status, payload);
      _markAllClaimRowsAsError();
      return;
    }
    btn.dispatchEvent(new CustomEvent("live-paper:evidence-updated", { bubbles: true }));
    for (const result of payload.results) {
      _applyResultToRow(result);
    }
  } catch (err) {
    console.error("[live-paper] re-verify-all network error", err);
    _markAllClaimRowsAsError();
  } finally {
    btn.disabled = false;
    btn.textContent = originalLabel;
    document.querySelectorAll(".lp-claim-reverify").forEach(function(b) {
      b.disabled = false;
      b.textContent = t("Re-verify");
    });
  }
}
function _applyResultToRow(result) {
  if (!result || !result.claim_id) return;
  const selector = '.lp-claim[data-claim-id="' + cssEscape(result.claim_id) + '"]';
  const row = document.querySelector(selector);
  if (!row) return;
  let nextStatus;
  if (result.ok === true) {
    nextStatus = result.status || "verified";
  } else if (result.fallback === true) {
    nextStatus = result.status || "stale";
    console.info(
      "[live-paper] re-verify-all fallback for %s: %s",
      result.claim_id,
      result.reason
    );
  } else {
    nextStatus = result.status || "error";
    console.warn("[live-paper] re-verify-all per-claim failure", result);
  }
  row.dataset.status = nextStatus;
  const badge = row.querySelector(".lp-claim-status");
  if (badge) {
    badge.dataset.status = nextStatus;
    badge.textContent = nextStatus;
    const note2 = result.reason || result.error || "";
    if (note2) badge.title = String(note2).slice(0, 240);
    else badge.removeAttribute("title");
  }
}
function _markAllClaimRowsAsError() {
  document.querySelectorAll(".lp-claim").forEach(function(row) {
    row.dataset.status = "error";
    const badge = row.querySelector(".lp-claim-status");
    if (badge) {
      badge.dataset.status = "error";
      badge.textContent = "error";
    }
  });
}

// src/scitex_live_paper/_django/static/live_paper/js/claims-sidebar.js
function renderClaimsSidebar(rootEl, claimsPayload, apiBase, evidence = /* @__PURE__ */ new Map()) {
  if (!claimsPayload || !Array.isArray(claimsPayload.claims)) return;
  const sidebar = ensureClaimsSidebar(rootEl);
  sidebar.hidden = false;
  bindClaimTabs(sidebar);
  const allClaims = sidebar.querySelector("#lp-all-claims-panel");
  const claims = claimsInText(claimsPayload.claims);
  const count = claims.length;
  const notes = inTextNotes(claimsPayload.claims);
  if (notes) allClaims.querySelector("#live-paper-trace-status").after(notes);
  sidebar.querySelector("#lp-all-claims-tab").textContent = t("All claims ({n})", { n: count });
  if (!count) {
    const message = document.createElement("p");
    message.className = "lp-no-claims";
    message.textContent = claimsPayload.claims.length ? t("No claim is registered in this version of the text.") : t("No claims yet. Register a claim to link a number to its data and code.");
    const how = document.createElement("p");
    how.className = "lp-no-claims-how";
    how.textContent = t("The author can do this in SciTeX Writer: select the whole number, right-click it, choose \u201CLink to source\u201D and the file it comes from. Then choose \u201CManuscript\u201D beside \u201CCompile\u201D, and compile.");
    allClaims.append(message, how);
  }
  const reVerifyEnabled = !!claimsPayload.re_verify_enabled;
  const pinnedCommit = claimsPayload.pinned_commit || null;
  if (reVerifyEnabled) {
    allClaims.append(renderReverifyAllButton(apiBase, pinnedCommit));
  }
  const container = document.createElement("div");
  container.className = "lp-claims-list";
  allClaims.querySelector("#lp-claim-type-results").append(container);
  return {
    feedContainer: container,
    bindClaimFilters: (setFilter) => bindClaimFilters(
      allClaims,
      claims,
      setFilter,
      claimsPayload.legend,
      claimsPayload.citations
    ),
    renderFeedEntry: (claim) => renderClaimRow(claim, apiBase, reVerifyEnabled, pinnedCommit, evidence.get(claim.claim_id), claimsPayload.legend)
  };
}
function normalize2(text2) {
  return String(text2 ?? "").normalize("NFKC").toLowerCase().trim();
}
function labelClaimTabs(tabList, claims, legend, citations) {
  const stats = kindStats(claims, legend);
  const cited = citationStats(citations);
  for (const tab of tabList.querySelectorAll(":scope > [role='tab']")) {
    const kind = tab.dataset.claimType;
    const counts = kind === "citation" ? cited : kind === "all" ? stats.all : stats.kinds[kind] ?? { verified: 0, total: 0 };
    const name = tab.dataset.claimLabel ?? tab.textContent.trim();
    tab.dataset.claimLabel = name;
    const count = document.createElement("span");
    count.className = "lp-claim-type-count";
    count.textContent = `(${counts.verified}/${counts.total})`;
    count.setAttribute("aria-hidden", "true");
    tab.replaceChildren(name, " ", count);
    tab.title = t("{name}: {verified} of {total} verified", { name, ...counts });
  }
}
function bindClaimFilters(panel, claims, setFilter, legend, citations) {
  const citationItems = Array.isArray(citations?.items) ? citations.items : [];
  const controls = panel.querySelector(".lp-claim-filters");
  const search = controls.querySelector("input");
  const tabList = controls.querySelector(".lp-claim-type-tabs");
  const results = panel.querySelector("#lp-claim-type-results");
  const status = results.querySelector(".lp-claim-filter-status");
  const feed = results.querySelector(".lp-claims-list");
  const citationList = renderCitationList(citationItems);
  results.append(citationList);
  const index = claims.map((claim) => ({
    id: claim.claim_id,
    type: claimKind(claim),
    text: normalize2([claim.claim_id, claim.claim_value, claimText(claim), claim.source_file, claim.file_path].join(" "))
  }));
  const relabel = () => {
    labelClaimTabs(tabList, claims, legend, citations);
    const byId = new Map(claims.map((claim) => [claim.claim_id, claim]));
    for (const row of feed?.querySelectorAll(".lp-claim[data-claim-id]") ?? []) {
      markPresent(row, byId.get(row.dataset.claimId));
    }
  };
  relabel();
  panel.addEventListener("live-paper:claims-changed", relabel);
  let type = "all";
  bindTabs(tabList, (tab) => {
    type = tab.dataset.claimType;
    results.setAttribute("aria-labelledby", tab.id);
    update();
  });
  function update() {
    const terms = normalize2(search.value).split(/\s+/).filter(Boolean);
    const showCitations = type === "citation";
    citationList.hidden = !showCitations;
    if (feed) feed.hidden = showCitations;
    if (showCitations) {
      let shown = 0;
      for (const row of citationList.children) {
        row.hidden = !terms.every((term) => row.dataset.search.includes(term));
        if (!row.hidden) shown += 1;
      }
      status.textContent = terms.length ? shown ? t("{shown} of {total} citations", { shown, total: citationItems.length }) : t("No citations match these filters.") : citations?.summary ?? (citationItems.length ? "" : t("No citations."));
      return;
    }
    if (type === "all" && !terms.length) {
      setFilter(null);
      status.textContent = "";
      return;
    }
    const matched = new Set(index.filter(
      (entry) => (type === "all" || type === entry.type) && terms.every((term) => entry.text.includes(term))
    ).map((entry) => entry.id));
    setFilter((entry) => matched.has(entry.id));
    status.textContent = matched.size ? t("{shown} of {total} claims", { shown: matched.size, total: claims.length }) : t("No claims match these filters.");
  }
  search.addEventListener("input", update);
  controls.hidden = false;
  update();
}
function renderCitationList(items) {
  const list = document.createElement("div");
  list.className = "lp-claims-list lp-citations-list";
  list.hidden = true;
  for (const item of items) {
    const row = document.createElement("div");
    row.className = "lp-claim lp-claim-selectable lp-citation-row";
    row.dataset.citationKey = item.cite_key;
    row.dataset.status = item.status;
    row.dataset.search = normalize2([item.cite_key, item.reference, item.doi].join(" "));
    row.tabIndex = 0;
    row.setAttribute("role", "button");
    const open = () => row.dispatchEvent(new CustomEvent("live-paper:citation", {
      bubbles: true,
      detail: { key: item.cite_key }
    }));
    row.addEventListener("click", open);
    row.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      open();
    });
    const text2 = document.createElement("span");
    text2.className = "lp-claim-value";
    const key = document.createElement("strong");
    key.textContent = item.cite_key;
    text2.append(key);
    if (item.reference) text2.append(" ", item.reference);
    const badge = document.createElement("span");
    badge.className = "lp-claim-status";
    badge.dataset.status = item.status;
    badge.textContent = item.status;
    if (item.reason) badge.title = item.reason;
    row.append(text2, badge);
    list.append(row);
  }
  return list;
}
function bindClaimTabs(sidebar) {
  bindTabs(sidebar.querySelector(".lp-claims-tabs"), (selected, refresh) => {
    const commentsWasHidden = sidebar.querySelector("#lp-comments-panel").hidden;
    for (const tab of sidebar.querySelectorAll(".lp-claims-tabs > [role='tab']")) {
      sidebar.querySelector("#" + tab.getAttribute("aria-controls")).hidden = tab !== selected;
    }
    sidebar.scrollTop = 0;
    if (commentsWasHidden && selected.id === "lp-comments-tab") {
      sidebar.dispatchEvent(new CustomEvent("live-paper:comments-tab", { bubbles: true }));
    }
    if (refresh && selected.id === "lp-selection-tab") {
      sidebar.dispatchEvent(new CustomEvent("live-paper:selection-tab", { bubbles: true }));
    }
  });
}
function bindTabs(tabList, onSelect) {
  const tabs = [...tabList.querySelectorAll(":scope > [role='tab']:not([hidden])")];
  function select(tab, refresh) {
    for (const button of tabs) {
      const active = button === tab;
      button.setAttribute("aria-selected", String(active));
      button.tabIndex = active ? 0 : -1;
    }
    onSelect(tab, refresh);
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", (event) => select(tab, event.isTrusted));
    tab.addEventListener("keydown", (event) => {
      const direction = { ArrowLeft: -1, ArrowRight: 1 };
      if (!(event.key in direction) && !["Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : (index + direction[event.key] + tabs.length) % tabs.length;
      select(tabs[next], true);
      tabs[next].focus();
    });
  });
}
function statusLabel(status) {
  const label = t(`status:${status}`);
  return label.startsWith("status:") ? status : label;
}
var BADGE_GROUPS = {
  "verification-verified": "verified",
  supported: "verified",
  "verification-contradicted": "failed",
  not_supported: "failed",
  "verification-unverifiable": "suspect",
  not_checkable: "suspect",
  no_evidence_graph: "suspect",
  declared_exception: "exception"
};
function markPresent(row, claim) {
  if (!claim) return;
  const group = presentGroup(claim);
  row.dataset.presentGroup = group;
  row.dataset.presentState = claim.present?.state ?? "";
  const stored = row.querySelector(":scope > .lp-claim-status")?.dataset.status;
  const holds = Boolean(stored) && stored !== "registered" && (BADGE_GROUPS[stored] ?? markMeaning(stored)) === group;
  row.dataset.badge = holds ? "stored" : "present";
  let chip = row.querySelector(":scope > .lp-claim-present");
  if (!chip) {
    chip = document.createElement("span");
    chip.className = "lp-claim-present";
    row.append(chip);
  }
  chip.dataset.group = group;
  chip.textContent = groupName(group, row);
  chip.title = presentSentence(claim, row);
}
function renderClaimRow(claim, apiBase, reVerifyEnabled, pinnedCommit, entry, legend) {
  const li = document.createElement("div");
  li.className = "lp-claim";
  li.dataset.claimId = claim.claim_id;
  li.dataset.status = claim.status || "registered";
  li.classList.add("lp-claim-selectable");
  li.addEventListener("click", function(event) {
    if (event.target.closest("button")) return;
    li.dispatchEvent(new CustomEvent("live-paper:claim", {
      bubbles: true,
      detail: { id: claim.claim_id, navigate: true }
    }));
  });
  const valueSpan = document.createElement("span");
  valueSpan.className = "lp-claim-value";
  valueSpan.textContent = claimText(claim) || claim.file_path || "(no value)";
  li.appendChild(valueSpan);
  const statusBadge = document.createElement("span");
  statusBadge.className = "lp-claim-status";
  const verified = verificationChip(entry, li);
  if (verified) {
    li.dataset.evidenceState = entry.state;
    li.dataset.verification = entry.verification.verdict;
    statusBadge.dataset.status = verified.status;
    statusBadge.textContent = verified.text;
    statusBadge.title = verified.title;
  } else if (entry) {
    li.dataset.evidenceState = entry.state;
    statusBadge.dataset.status = entry.state;
    statusBadge.textContent = shortStateLabel(entry).replace(/(Not supported|Not checkable|No graph|Declared by hand|Supported)$/, (name) => t(name));
    const full = (entry.symbol ? entry.symbol + " " : "") + (entry.label || entry.state);
    statusBadge.title = entry.reason ? `${full}: ${String(entry.reason).slice(0, 240)}` : full;
  } else {
    statusBadge.dataset.status = claim.status || "registered";
    statusBadge.textContent = statusLabel(claim.status || "registered");
  }
  li.appendChild(statusBadge);
  if (reVerifyEnabled) {
    const btn = document.createElement("button");
    btn.className = "lp-claim-reverify";
    btn.type = "button";
    btn.textContent = t("Re-verify");
    btn.dataset.claimId = claim.claim_id;
    btn.addEventListener("click", function() {
      void reverifyClaim(li, claim.claim_id, pinnedCommit, apiBase);
    });
    li.appendChild(btn);
  }
  markPresent(li, claim);
  return li;
}
async function reverifyClaim(rowEl, claimId, pinnedCommit, apiBase) {
  const statusBadge = rowEl.querySelector(".lp-claim-status");
  const btn = rowEl.querySelector(".lp-claim-reverify");
  if (btn) {
    btn.disabled = true;
    btn.textContent = t("Verifying\u2026");
  }
  if (statusBadge) {
    statusBadge.dataset.status = "verifying";
    statusBadge.textContent = t("verifying");
  }
  try {
    const body = { claim_id: claimId };
    if (pinnedCommit) body.pinned_commit = pinnedCommit;
    const res = await fetch(withBundleContext(apiBase + "claim/verify"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const payload = await res.json();
    if (res.ok) rowEl.dispatchEvent(new CustomEvent("live-paper:evidence-updated", { bubbles: true }));
    let nextStatus;
    let statusNote = "";
    if (res.status === 200 && payload.ok === true) {
      nextStatus = payload.status || "verified";
    } else if (res.status === 200 && payload.fallback === true) {
      nextStatus = payload.status || "stale";
      statusNote = payload.reason || "";
      console.info("[live-paper] re-verify fallback:", payload.reason);
    } else {
      nextStatus = "error";
      statusNote = payload.reason || payload.error || "HTTP " + res.status;
      console.error("[live-paper] re-verify failed", res.status, payload);
    }
    rowEl.dataset.status = nextStatus;
    if (statusBadge) {
      statusBadge.dataset.status = nextStatus;
      statusBadge.textContent = nextStatus;
      if (statusNote) statusBadge.title = String(statusNote).slice(0, 240);
      else statusBadge.removeAttribute("title");
    }
  } catch (err) {
    console.error("[live-paper] re-verify network error", err);
    if (statusBadge) {
      statusBadge.dataset.status = "error";
      statusBadge.textContent = t("error");
      statusBadge.title = String(err && err.message || err).slice(0, 240);
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = t("Re-verify");
    }
  }
}

// src/scitex_live_paper/_renderer/assets/host-cover.js
var BAND = 120;
function hostCover(rootEl) {
  const box = rootEl.getBoundingClientRect();
  const doc = rootEl.ownerDocument;
  const elements = /* @__PURE__ */ new Set();
  let cover = 0;
  for (let y = window.innerHeight - 2; y > window.innerHeight - BAND; y -= 12) {
    for (const fraction of [0.05, 0.25, 0.5, 0.75, 0.95]) {
      const x = box.left + box.width * fraction;
      for (const element2 of doc.elementsFromPoint?.(x, y) ?? []) {
        if (rootEl.contains(element2) || element2.contains(rootEl)) continue;
        const fixed = fixedAncestor(element2);
        if (!fixed || fixed.contains(rootEl) || elements.has(fixed)) continue;
        elements.add(fixed);
        const rect = fixed.getBoundingClientRect();
        if (rect.top > window.innerHeight / 2) cover = Math.max(cover, window.innerHeight - rect.top);
      }
    }
  }
  return { cover: Math.min(cover, window.innerHeight / 4), elements };
}
function fixedAncestor(element2) {
  for (let node = element2; node && node.nodeType === 1; node = node.parentElement) {
    const position = getComputedStyle(node).position;
    if (position === "fixed" || position === "sticky") return node;
  }
  return null;
}

// src/scitex_live_paper/_django/static/live_paper/js/wheel-to-paper.js
function wheelPixels(event, scroller) {
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? scroller.clientHeight : 1;
  return { top: event.deltaY * unit, left: event.deltaX * unit };
}
function scrollsItself(element2, dx, dy) {
  const style = getComputedStyle(element2);
  const y = /(auto|scroll)/.test(style.overflowY) && element2.scrollHeight - element2.clientHeight > 1 && (dy < 0 ? element2.scrollTop > 0 : dy > 0 && element2.scrollTop < element2.scrollHeight - element2.clientHeight - 1);
  const x = /(auto|scroll)/.test(style.overflowX) && element2.scrollWidth - element2.clientWidth > 1 && (dx < 0 ? element2.scrollLeft > 0 : dx > 0 && element2.scrollLeft < element2.scrollWidth - element2.clientWidth - 1);
  return y || x;
}
function bindWheelToPaper(rootEl) {
  const scroller = rootEl.querySelector(".lp-reader-document");
  if (!scroller) return () => {
  };
  const listeners = new AbortController();
  const own = [scroller, rootEl.querySelector("#live-paper-navigation"), rootEl.querySelector("#live-paper-claims")].filter(Boolean);
  const onWheel = (event) => {
    if (event.ctrlKey || event.metaKey || event.defaultPrevented) return;
    const target = event.target instanceof Element ? event.target : null;
    if (!target || own.some((pane) => pane.contains(target))) return;
    if (!scroller.offsetParent) return;
    const delta = wheelPixels(event, scroller);
    for (let node = target; node && node !== document.body; node = node.parentElement) {
      if (scrollsItself(node, delta.left, delta.top)) return;
    }
    scroller.scrollBy({ top: delta.top, left: delta.left, behavior: "instant" });
  };
  const options = { passive: true, signal: listeners.signal };
  rootEl.addEventListener("wheel", onWheel, options);
  const header = rootEl.previousElementSibling;
  if (header?.matches("[data-stx-app-header]")) header.addEventListener("wheel", onWheel, options);
  return () => listeners.abort();
}

// src/scitex_live_paper/_django/static/live_paper/js/reader-layout.js
function isNarrowReader(rootEl) {
  const style = getComputedStyle(rootEl);
  const width = rootEl.clientWidth - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0);
  return width <= 750;
}
function showEvidenceDrawer(rootEl) {
  const toggle = rootEl.querySelector(".lp-reader-evidence-toggle");
  if (getComputedStyle(toggle).display !== "none" && toggle.getAttribute("aria-expanded") === "false") {
    toggle.click();
  }
}
function hideEvidenceDrawer(rootEl) {
  const toggle = rootEl.querySelector(".lp-reader-evidence-toggle");
  if (getComputedStyle(toggle).display === "none") return null;
  const sidebar = rootEl.querySelector("#live-paper-claims");
  sidebar.removeAttribute("data-drawer-open");
  sidebar.setAttribute("data-document-focused", "");
  toggle.setAttribute("aria-expanded", "false");
  return toggle;
}
function markInHtml(frame, id) {
  const doc = frame.contentDocument;
  const marks = [...doc?.querySelectorAll("mark.lp-claim-span[data-claim-id]") ?? []];
  const places = marks.filter((mark) => mark.dataset.claimId === id);
  if (!places.length) return false;
  for (const mark of marks) mark.toggleAttribute("data-lp-active", mark.dataset.claimId === id);
  const view = frame.contentWindow;
  const inSight = places.some((mark) => {
    const box = mark.getBoundingClientRect();
    return box.top >= 0 && box.bottom <= view.innerHeight;
  });
  if (!inSight) view.scrollBy({ top: places[0].getBoundingClientRect().top - view.innerHeight / 2 });
  return true;
}
function bindManuscriptFormats(rootEl, navigation2) {
  const tabs = rootEl.querySelector(".lp-format-tabs");
  if (!tabs) return { showPdf: () => {
  }, showInHtml: () => null };
  const pdfTab = tabs.querySelector("#lp-format-pdf");
  const pdf = rootEl.querySelector("#lp-format-panel-pdf");
  const html = rootEl.querySelector("#lp-format-panel-html");
  const frame = html.querySelector("iframe");
  bindTabs(tabs, (selected) => {
    const showPdf = selected === pdfTab;
    rootEl.dataset.manuscriptFormat = showPdf ? "pdf" : "html";
    pdf.hidden = navigation2.hidden = !showPdf;
    html.hidden = showPdf;
    if (!showPdf) {
      hideEvidenceDrawer(rootEl);
      if (!frame.hasAttribute("src")) frame.src = frame.dataset.src;
    }
  });
  window.addEventListener("message", (event) => {
    if (html.hidden || event.origin !== location.origin || event.source !== frame.contentWindow || typeof event.data?.id !== "string") return;
    if (event.data.type === "live-paper:html-claim") {
      rootEl.dispatchEvent(new CustomEvent("live-paper:claim", { detail: { id: event.data.id } }));
    } else if (event.data.type === "live-paper:html-figure") {
      rootEl.dispatchEvent(new CustomEvent("live-paper:evidence-request", {
        detail: { port: "figure", target: event.data.id }
      }));
    }
  });
  return {
    showPdf: () => {
      if (pdf.hidden) pdfTab.click();
    },
    showInHtml: (id) => html.hidden ? null : markInHtml(frame, id)
  };
}
function bindPdfTheme(rootEl) {
  const picker = rootEl.querySelector(".lp-pdf-theme");
  const key = "live-paper.pdf-theme";
  let saved;
  try {
    saved = localStorage.getItem(key);
  } catch {
  }
  if (saved === "light" || saved === "dark") picker.value = saved;
  rootEl.dataset.pdfTheme = picker.value;
  picker.closest("label").hidden = false;
  picker.addEventListener("change", () => {
    rootEl.dataset.pdfTheme = picker.value;
    try {
      localStorage.setItem(key, picker.value);
    } catch {
    }
  });
}
function bindReaderLayout(rootEl) {
  const header = rootEl.previousElementSibling;
  const shell = rootEl.closest("#main-content");
  const frame = rootEl.closest(".workspace-three-col");
  if (frame && frame.getBoundingClientRect().top <= 0) frame.style.maxHeight = "none";
  const watched = /* @__PURE__ */ new Set();
  const fitReader = () => {
    const top = rootEl.getBoundingClientRect().top;
    const bottom = shell?.getBoundingClientRect().bottom;
    const host = hostCover(rootEl);
    for (const element2 of host.elements) {
      if (watched.has(element2)) continue;
      watched.add(element2);
      observer.observe(element2);
    }
    rootEl.style.setProperty("--lp-host-cover", Math.ceil(host.cover) + "px");
    const visible = window.innerHeight;
    const height = Math.floor(Math.min(bottom ?? visible, visible) - top);
    if (height > 0) rootEl.style.setProperty("--lp-reader-height", height + "px");
    const workspace2 = rootEl.querySelector(".lp-reader-workspace");
    if (workspace2 && height > 0) {
      const above = workspace2.getBoundingClientRect().top - top;
      const below = parseFloat(getComputedStyle(rootEl).paddingBottom) || 0;
      rootEl.style.setProperty("--lp-workspace-height", Math.max(0, height - above - below) + "px");
    }
  };
  const observer = new ResizeObserver(fitReader);
  if (shell) observer.observe(shell);
  if (header) observer.observe(header);
  const workspace = rootEl.querySelector(".lp-reader-workspace");
  if (workspace) observer.observe(workspace);
  window.addEventListener("resize", fitReader);
  new MutationObserver(() => requestAnimationFrame(fitReader)).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-stx-immersive"]
  });
  fitReader();
  window.addEventListener("load", fitReader, { once: true });
  let pending = 0;
  new MutationObserver(() => {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(fitReader);
  }).observe(rootEl.ownerDocument.body, { childList: true });
  setTimeout(fitReader, 1500);
  setTimeout(fitReader, 4e3);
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
function bindPagesToggle(rootEl) {
  const button = rootEl.querySelector(".lp-reader-pages-toggle");
  const list = rootEl.querySelector("#live-paper-navigation");
  if (!button || !list) return;
  button.addEventListener("click", () => list.querySelector(".rpdf-nav-toggle")?.click());
  new MutationObserver(() => {
    const open = !list.hasAttribute("data-collapsed");
    const closedNow = !open && button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(open));
    if (closedNow && getComputedStyle(button).display !== "none") button.focus();
  }).observe(list, { attributes: true, attributeFilter: ["data-collapsed", "hidden"] });
}
function movePickerIntoHeaderSlot(rootEl) {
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

// src/scitex_live_paper/_django/static/live_paper/js/pdf-viewer.js
var PAGE2 = ".lp-pdf-page-slot";
var PDFViewer = class {
  constructor(options) {
    this.container = options.container;
    this.apiBase = options.apiBase;
    this.claims = [];
    this.coverageByPage = /* @__PURE__ */ new Map();
    this.comments = [];
    this.pageSurfaces = /* @__PURE__ */ new Map();
    const bibliography = createBibliographyHighlights(options.citationVerification, options.onCitationSelect);
    const paper = this.container.closest(".lp-reader-document") || this.container;
    const searchAnchor = document.createElement("div");
    searchAnchor.className = "lp-pdf-search-anchor";
    paper.prepend(searchAnchor);
    const search = createPdfSearch({
      host: searchAnchor,
      scope: paper,
      goTo: (target) => this.navigation.goTo(target)
    });
    this.search = search;
    this.navigation = createPdfNavigation({
      ...options.navigation,
      pdfjs: options.pdfjs,
      onDocument: (doc) => {
        bibliography.documentLoaded(doc);
        search.documentLoaded(doc);
      }
    });
    followWords(options.navigation?.container);
    this.container.classList.add("pdf-viewer-host");
    this.releasePressAreas = bindPressAreas(this.container, PAGE2);
    this.provider = createRichPdfViewer({
      container: this.container,
      feedContainer: options.feedContainer,
      // The SDK renders pages; the paged list hands it only the pages near
      // the viewport, so a long paper opens and scrolls at the cost of ~3 pages.
      createPdfViewer: createPagedPdfViewer(options.createPdfViewer),
      rendererOptions: {
        pdfjs: this.navigation.runtime,
        workerSrc: options.workerSrc,
        // Fit page (the default) means a whole page at once: the reader
        // never scrolls inside a page to read it (Ctrl + 0 returns here);
        // fit width (W) fills the pane's width instead.
        fitHeight: () => this.fitMode === "width" ? null : pageHeight(this.container),
        hooks: {
          // Every page's slot exists from the start: the rail, claim jumps and
          // notes reach a page before it is rendered.
          onPageLayout: (page, viewport, surface) => {
            this.pageSurfaces.set(page, { viewport, surface });
            this.navigation.pageRendered(page, surface);
          },
          // The page list's own picture of it, too.
          onDarkPage: (page) => {
            const picture = options.navigation?.container?.querySelector(`.rpdf-nav-pages canvas[data-page="${page}"]`);
            if (picture) picture.dataset.paper = "dark";
          },
          onPageRender: (page, _viewport, surface) => {
            bibliography.pageRendered(page, surface);
            search.pageRendered(page, surface);
            paintClaimCoverage(surface, this.coverageByPage.get(this.docType + ":" + page));
          }
        },
        textLayer: true,
        linkLayer: true
      },
      ports: {
        documents: { resolve: (docType) => ({
          id: String(docType || "manuscript"),
          // A stable URL: the server's content ETag keeps the PDF cacheable.
          src: withBundleContext(this.apiBase + "pdf?doc_type=" + encodeURIComponent(docType || "manuscript"))
        }) },
        // Each document shows the claims printed in it (main text / supplement).
        overlays: { list: (document2) => this.claims.flatMap((claim) => toOverlays(claim, document2?.id)) },
        feed: options.feedContainer && {
          list: (document2) => this.claims.map((claim) => ({
            id: claim.claim_id,
            label: claim.claim_id,
            overlayId: toOverlay(claim, document2?.id)?.id,
            data: claim
          })),
          renderEntry: (entry) => options.renderFeedEntry(entry.data),
          navigate: (overlay) => {
            options.showPdf?.();
            this.navigation.goTo(overlay);
          }
        },
        comments: {
          list: (document2) => this.comments.filter((c) => commentIn(c, document2?.id)).map(toComment),
          create: async (document2, target, body) => {
            const nativeTarget = target.overlayId ? { claim_id: target.overlayId } : {
              page: target.page,
              bbox: target.bbox,
              ...document2?.id && document2.id !== "manuscript" ? { document: document2.id } : {}
            };
            const comment = await postComment(this.apiBase, { body, target: nativeTarget });
            this.comments.push(comment);
            return toComment(comment);
          }
        },
        preview: options.inlineEvidence && { render: (panel, overlay, signal2) => {
          const claim = this.claims.find((claim2) => claim2.claim_id === overlay.id);
          if (claim) renderEvidencePreview(panel, claim, this.apiBase, signal2);
        } },
        events: { emit: (event) => {
          const fromFeed = event.type === "feed-select";
          const fromOverlay = !options.inlineEvidence && event.overlay && (event.type === "overlay-select" || event.type === "overlay-preview");
          if (fromFeed || fromOverlay) {
            this.container.dispatchEvent(new CustomEvent("live-paper:claim", {
              bubbles: true,
              detail: {
                id: fromFeed ? event.entry.id : event.overlay.id,
                preview: event.type === "overlay-preview"
              }
            }));
          }
          if (fromOverlay && event.type === "overlay-select" && event.overlay.target?.figureId) {
            this.container.dispatchEvent(new CustomEvent("live-paper:evidence-request", {
              bubbles: true,
              detail: { port: "figure", target: event.overlay.target.figureId }
            }));
          }
          this.container.dispatchEvent(new CustomEvent("live-paper:pdf", { bubbles: true, detail: event }));
        } }
      }
    });
    this.zoomListeners = new AbortController();
    const { signal } = this.zoomListeners;
    const manuscript = this.container.closest(".lp-reader-document") || this.container;
    bindScopedZoom(manuscript, (action, point) => this.zoomAt(action, point), signal);
    const navigation2 = options.navigation.container;
    bindScopedZoom(navigation2, (action) => zoomNavigation(navigation2, action), signal);
    options.bindClaimFilters?.(this.provider.setFeedFilter);
    this.provider.renderer.setInteractive(false);
    if (options.evidencePane) {
      this.stopEvidencePane = bindEvidencePane(this.container, (anchor) => {
        const label = anchor.getAttribute("aria-label");
        const key = anchor.dataset.citationKey;
        if (key) {
          const record = options.citationVerification;
          const citation = record && Object.hasOwn(record, key) ? record[key] : null;
          return { label, render: (panel) => {
            const item = citation?.citation_claim ?? { ...citation, status: citation?.status ?? "unknown", reference: key };
            panel.append(citationSourceElement(item, options.citationMeanings, { compact: true }));
          } };
        }
        const claim = this.claims.find((item) => item.claim_id === anchor.dataset.overlayId);
        if (!["value", "statistic"].includes(claimKind(claim))) return null;
        return { label, render: (panel) => renderNumberSource(panel, claim) };
      });
    }
  }
  /** Show the claim's mark: in its document (switching to it first), then select it. */
  async goToClaim(overlay) {
    if (!await this.showDocument(overlay.document ?? "manuscript")) return;
    const stays = this.isOnView(overlay.id);
    this.provider.selectOverlay(overlay.id);
    if (!stays) this.navigation.goTo(overlay);
  }
  /** Whether a mark of claim *id* is wholly on view in the reader. */
  isOnView(id) {
    const view = (this.container.closest(".lp-reader-document") || this.container).getBoundingClientRect();
    return [...this.container.querySelectorAll(".lp-rich-overlay")].some((mark) => {
      const box = mark.getBoundingClientRect();
      return mark.dataset.overlayId === id && box.height > 0 && box.top >= Math.max(view.top, 0) && box.bottom <= Math.min(view.bottom, window.innerHeight);
    });
  }
  /** Bring *target* ({document?, page, bbox?}) into view, in its document. */
  async goTo(target) {
    if (!await this.showDocument(target.document ?? "manuscript")) return;
    this.navigation.goTo(target);
  }
  setClaims(claims) {
    this.claims = claims || [];
    this.provider.setOverlays(this.claims.flatMap((claim) => toOverlays(claim, this.docType)));
  }
  setCoverage(findings) {
    this.coverageByPage.clear();
    for (const finding of findings) {
      const key = (finding.document ?? "manuscript") + ":" + finding.page;
      const page = this.coverageByPage.get(key) || [];
      page.push(finding);
      this.coverageByPage.set(key, page);
    }
    for (const [page, { surface }] of this.pageSurfaces) {
      paintClaimCoverage(surface, this.coverageByPage.get(this.docType + ":" + page));
    }
  }
  setComments(comments) {
    this.comments = comments || [];
    this.provider.setComments(this.comments.filter((c) => commentIn(c, this.docType)).map(toComment));
  }
  /**
   * Switch to another bundle PDF (`manuscript` / `supplementary`). Resolves
   * true once it is shown; switches are queued, so quick clicks never mix two
   * documents. The container announces each switch (`live-paper:document`,
   * detail `{document}`).
   */
  showDocument(docType) {
    this.switching = (this.switching ?? Promise.resolve()).then(async () => {
      if (docType === this.docType && this.loaded) return true;
      const shown = await this.load(docType);
      if (shown) {
        this.container.dispatchEvent(new CustomEvent("live-paper:document", {
          bubbles: true,
          detail: { document: docType }
        }));
      }
      return shown;
    });
    return this.switching;
  }
  async load(docType = "manuscript") {
    this.docType = docType;
    this.loaded = false;
    this.pageSurfaces.clear();
    try {
      await this.provider.load(docType);
      await this.provider.renderer.fitWidth();
      this.navigation.finishRender();
      this.loaded = true;
      this.watchFitWidth();
      return true;
    } catch (error) {
      console.warn("[pdf-viewer] load failed:", error);
      this.renderPlaceholder();
      return false;
    }
  }
  /** Refit (a whole page) when the reader's width or height changes. */
  watchFitWidth() {
    this.resizeObserver?.disconnect();
    const scroller = readerScroller(this.container);
    const above = () => this.container.getBoundingClientRect().top - (scroller instanceof Element ? scroller.getBoundingClientRect().top - scroller.scrollTop : 0);
    const size = () => [
      this.container.clientWidth,
      Math.round(above()) * 1e5 + Math.round(pageHeight(this.container) ?? 0)
    ];
    let [width, height] = size();
    this.resizeObserver = new ResizeObserver(() => {
      const [nextWidth, nextHeight] = size();
      if (nextWidth <= 0 || Math.abs(nextWidth - width) < 2 && Math.abs(nextHeight - height) < 2) return;
      [width, height] = [nextWidth, nextHeight];
      clearTimeout(this.resizeTimer);
      if (this.manualZoom === void 0) {
        this.resizeTimer = setTimeout(() => this.queueZoom(null), 180);
      }
    });
    this.resizeObserver.observe(this.container);
    if (scroller instanceof Element) {
      this.resizeObserver.observe(scroller);
      for (const child of scroller.children) {
        if (child !== this.container) this.resizeObserver.observe(child);
      }
    }
  }
  noteTarget(page, point) {
    const view = this.pageSurfaces.get(page);
    if (!view?.surface.element.isConnected || !point) return null;
    const { viewport, surface } = view;
    const rect = surface.element.getBoundingClientRect();
    const x = Math.max(0, Math.min(viewport.width - 1, (point.x - rect.left) * viewport.width / rect.width));
    const y = Math.max(0, Math.min(viewport.height - 1, (point.y - rect.top) * viewport.height / rect.height));
    const a = surface.viewportToPdfPoint(x, y);
    const b = surface.viewportToPdfPoint(x + 1, y + 1);
    return { page, bbox: [
      Math.min(a[0], b[0]),
      Math.min(a[1], b[1]),
      Math.max(a[0], b[0]),
      Math.max(a[1], b[1])
    ], ...this.docType && this.docType !== "manuscript" ? { document: this.docType } : {} };
  }
  currentPage() {
    const viewport = readerScroller(this.container).getBoundingClientRect();
    const pages = [...this.container.querySelectorAll(PAGE2)];
    const visible = pages.findIndex((page) => page.getBoundingClientRect().bottom > viewport.top);
    return visible >= 0 ? visible + 1 : pages.length ? 1 : null;
  }
  zoomAt(action, point) {
    if (!this.loaded) return false;
    clearTimeout(this.resizeTimer);
    if (action === "reset" || action === "fit-width") {
      this.fitMode = action === "fit-width" ? "width" : "page";
      this.manualZoom = void 0;
    } else {
      const current = this.manualZoom ?? this.provider.renderer.getScale();
      const factor = action === "in" ? 1.2 : 1 / 1.2;
      const minimum = Math.min(current, 0.25);
      const maximum = Math.max(current, 4);
      this.manualZoom = Math.max(minimum, Math.min(maximum, current * factor));
    }
    this.queueZoom(this.manualZoom ?? null, point);
  }
  async queueZoom(scale, point) {
    this.pendingZoom = { scale, point };
    if (this.zooming) return;
    this.zooming = true;
    try {
      while (this.pendingZoom && !this.zoomListeners.signal.aborted) {
        const next = this.pendingZoom;
        this.pendingZoom = null;
        const renderer = this.provider.renderer;
        if (next.scale !== null && next.scale === renderer.getScale()) continue;
        await this.keepPosition(next.scale, next.point);
      }
    } catch (error) {
      console.warn("[pdf-viewer] zoom failed:", error);
    } finally {
      this.zooming = false;
    }
  }
  /** Zoom to `scale` (null: fit width) keeping the page under `point` (or the top) in place. */
  async keepPosition(scale, point) {
    const renderer = this.provider.renderer;
    const scroller = readerScroller(this.container);
    const bounds = scroller.getBoundingClientRect();
    const y = point?.y ?? Math.max(0, bounds.top);
    const pages = [...this.container.querySelectorAll(PAGE2)];
    const index = pages.findIndex((page) => page.getBoundingClientRect().bottom > y);
    const before = pages[index]?.getBoundingClientRect();
    const fractionY = before && Math.max(0, Math.min(1, (y - before.top) / before.height));
    const fractionX = before && point && point.x >= before.left && point.x <= before.right ? (point.x - before.left) / before.width : null;
    const restore = () => {
      const after = this.container.querySelectorAll(PAGE2)[index]?.getBoundingClientRect();
      if (!before || !after) return;
      scroller.scrollBy({
        top: after.top - before.top + fractionY * (after.height - before.height),
        left: fractionX === null ? 0 : after.left + fractionX * after.width - point.x,
        behavior: "instant"
      });
    };
    const target = scale ?? renderer.fitScale?.();
    if (typeof renderer.resize === "function" && target) {
      renderer.resize(target);
      restore();
      await renderer.setScale(target);
      return;
    }
    await (scale === null ? renderer.fitWidth() : renderer.setScale(scale));
    restore();
  }
  clear() {
    this.container.replaceChildren();
  }
  renderPlaceholder(message = t("No PDF available.")) {
    this.clear();
    const placeholder = document.createElement("p");
    placeholder.className = "pdf-placeholder";
    placeholder.textContent = message;
    this.container.append(placeholder);
  }
  render() {
    return this.provider.renderer.setScale(this.provider.renderer.getScale());
  }
  setZoom(delta) {
    return this.provider.renderer.setScale(Math.max(0.4, Math.min(3, this.provider.renderer.getScale() + delta)));
  }
  setFitWidth() {
    return this.provider.renderer.fitWidth();
  }
  get zoomPercent() {
    return Math.round(this.provider.renderer.getScale() * 100);
  }
  destroy() {
    clearTimeout(this.resizeTimer);
    this.resizeObserver?.disconnect();
    this.zoomListeners.abort();
    this.pageSurfaces.clear();
    this.stopEvidencePane?.();
    this.stopContextMenu?.();
    this.releasePressAreas();
    this.navigation.destroy();
    this.provider.destroy();
  }
};
function readerScroller(container) {
  for (let node = container.parentElement; node; node = node.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(node).overflowY)) return node;
  }
  return container.ownerDocument.scrollingElement;
}
function pageHeight(container) {
  const root2 = container.closest("#live-paper-root");
  if (root2 && isNarrowReader(root2)) return null;
  const view = container.ownerDocument.defaultView;
  if (view?.matchMedia?.("(pointer: coarse)").matches && view.innerHeight < 500) return null;
  const scroller = readerScroller(container);
  if (!(scroller instanceof Element) || scroller === container.ownerDocument.scrollingElement) return null;
  const style = getComputedStyle(scroller);
  const top = parseFloat(style.paddingTop) || 0;
  const bottom = parseFloat(style.paddingBottom) || 0;
  const above = container.getBoundingClientRect().top - scroller.getBoundingClientRect().top + scroller.scrollTop - top;
  const height = scroller.clientHeight - top - bottom - Math.max(0, above) - 8;
  return height > 0 ? height : null;
}
function zoomNavigation(container, action) {
  if (container.hasAttribute("data-collapsed")) return false;
  const list = container.querySelector(".rpdf-nav-content > :not([hidden]) > :is(.rpdf-nav-pages, .rpdf-nav-bookmarks)");
  if (!list) return false;
  const zoom = Number(list.style.zoom || 1);
  list.style.zoom = String(action === "reset" ? 1 : Math.max(0.5, Math.min(3, zoom + (action === "in" ? 0.2 : -0.2))));
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-downloads.js
function bindPdfDownloads(root2, claims, original) {
  const options = root2.querySelector(".lp-pdf-download");
  if (!options) return;
  const status = options.querySelector("[role='status']");
  const menu = options.querySelector("details");
  const buttons = [...options.querySelectorAll("button")];
  function graphSelection() {
    const detail = root2.querySelector(".lp-claim-detail");
    const svg = detail?.querySelector(
      ".lp-claim-chain > img.lp-graph-image, .lp-claim-dag-svg :is(img.lp-graph-image, svg)"
    );
    return svg ? { svg, claim: detail.dataset.claimId } : null;
  }
  const withGraph = options.querySelector('[data-pdf-export="graph"]');
  let busy = false;
  function update() {
    withGraph.disabled = busy || !graphSelection();
  }
  const sidebar = root2.querySelector(".live-paper-claims");
  if (sidebar) new MutationObserver(update).observe(sidebar, { childList: true, subtree: true });
  for (const button of buttons) {
    button.addEventListener("click", async () => {
      if (busy) return;
      const graph = button === withGraph ? graphSelection() : null;
      if (button === withGraph && !graph) return;
      const style = getComputedStyle(root2);
      const marks = claims.flatMap((claim) => toOverlays(claim)).map((mark) => ({
        ...mark,
        color: pdfColor(style, mark.status)
      }));
      const graphCopy = graph && { ...graph, svg: graph.svg.cloneNode(true) };
      busy = true;
      buttons.forEach((control) => {
        control.disabled = true;
      });
      status.textContent = t("Preparing PDF\u2026");
      try {
        const module = await import(options.dataset.exportSrc || new URL("./pdf-export-entry.js", import.meta.url).href);
        const response = await fetch(original);
        if (!response.ok) throw new Error(t("Original PDF could not be downloaded."));
        const bytes = await module.exportReaderPdf(await response.arrayBuffer(), marks, graphCopy);
        const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
        const link2 = document.createElement("a");
        link2.href = url;
        link2.download = graph ? "manuscript-with-evidence-graph.pdf" : "manuscript-highlighted.pdf";
        link2.click();
        menu.open = false;
        setTimeout(() => URL.revokeObjectURL(url), 3e4);
        status.textContent = "";
      } catch (error) {
        status.textContent = error.message || t("PDF export failed.");
      } finally {
        busy = false;
        buttons.forEach((control) => {
          control.disabled = false;
        });
        update();
      }
    });
  }
  update();
  options.hidden = false;
}
function pdfColor(style, status) {
  const group = ["sentence", "neutral"].includes(status) ? "sentence" : status === "changed" ? "failed" : markMeaning(status);
  const hex = style.getPropertyValue("--lp-group-" + group).trim();
  const digits = /^#[\da-f]{6}$/i.test(hex) ? hex.slice(1) : "6e7681";
  return digits.match(/../g).map((value) => parseInt(value, 16) / 255);
}

// src/scitex_live_paper/_django/static/live_paper/js/menus.js
var OPEN_MENUS = "details[data-lp-menu][open]";
function bindMenus(doc = document) {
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
    for (const menu of menus) {
      menu.open = false;
      menu.querySelector(":scope > summary")?.focus({ preventScroll: true });
    }
  }, true);
  view.addEventListener("blur", () => closeAll());
  doc.addEventListener("focusin", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    closeAll(target?.closest("details[data-lp-menu]") ?? null);
  });
  doc.addEventListener("toggle", (event) => {
    const menu = event.target;
    if (menu instanceof Element && menu.matches(OPEN_MENUS)) closeAll(menu);
  }, true);
}

// src/scitex_live_paper/_django/static/live_paper/js/download-sizes.js
var UNITS = ["B", "KB", "MB", "GB"];
function formatBytes2(bytes) {
  let value = Number(bytes);
  let unit = 0;
  while (value >= 1e3 && unit < UNITS.length - 1) {
    value /= 1e3;
    unit += 1;
  }
  return unit === 0 ? `${value} B` : `${value.toFixed(1)} ${UNITS[unit]}`;
}
function show(box, key, size) {
  for (const label of box.querySelectorAll(`[data-size-for="${key}"]`)) {
    label.textContent = size ? (size.exact ? "" : "\u2248 ") + formatBytes2(size.bytes) : "";
    label.hidden = !size;
  }
}
function bindDownloadSizes(rootEl, url) {
  const box = rootEl.querySelector(".lp-pdf-download");
  if (!box || !url) return;
  const ask = (href, measure) => {
    const target = new URL(href, location.href);
    if (measure) target.searchParams.set("measure", "1");
    return fetch(target, { credentials: "same-origin" }).then((response) => {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    });
  };
  ask(url, false).then((sizes) => {
    show(box, "pdf", sizes.pdf);
    show(box, "pdf_exports", sizes.pdf_exports);
  }).catch(() => {
  });
  const generated = {
    html: box.querySelector("[data-single-file-download]"),
    zip: box.querySelector("[data-bundle-download]")
  };
  const menu = box.querySelector("details");
  let asked = false;
  menu?.addEventListener("toggle", () => {
    if (!menu.open || asked) return;
    asked = true;
    for (const [key, link2] of Object.entries(generated)) {
      if (!link2?.href || link2.hidden) continue;
      const labels2 = box.querySelectorAll(`[data-size-for="${key}"]`);
      for (const label of labels2) {
        label.textContent = t("calculating\u2026");
        label.title = t("Working out the size");
        label.hidden = false;
      }
      ask(link2.href, true).then((size) => show(box, key, size)).catch(() => show(box, key, null)).finally(() => labels2.forEach((label) => label.removeAttribute("title")));
    }
  });
}

// src/scitex_live_paper/_django/static/live_paper/js/document-switch.js
var LABELS2 = { manuscript: "Main", supplementary: "Supplementary" };
function bindDocumentSwitch(rootEl, pdfContainer, viewer, documents) {
  const types = (documents || []).map((doc) => doc?.doc_type ?? doc).filter((type) => LABELS2[type]);
  if (types.length < 2) return null;
  const bar = document.createElement("div");
  bar.className = "lp-document-switch";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", t("Document"));
  const buttons = /* @__PURE__ */ new Map();
  for (const type of types) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.document = type;
    button.textContent = t(LABELS2[type]);
    button.setAttribute("aria-pressed", String(type === (viewer.docType ?? "manuscript")));
    button.addEventListener("click", () => void viewer.showDocument(type));
    buttons.set(type, button);
    bar.append(button);
  }
  const status = rootEl.querySelector(".live-paper-status");
  const scroller = pdfContainer.closest(".lp-reader-document") ?? pdfContainer;
  const place = () => {
    const inToolbar = Boolean(status) && !isNarrowReader(rootEl);
    bar.dataset.place = inToolbar ? "toolbar" : "paper";
    if (!inToolbar) {
      if (bar.nextElementSibling !== scroller) scroller.before(bar);
      return;
    }
    const tabs = status.querySelector(".lp-format-tabs");
    if (tabs && bar.previousElementSibling !== tabs) tabs.after(bar);
    else if (!tabs && bar.parentElement !== status) status.prepend(bar);
  };
  place();
  new ResizeObserver(place).observe(rootEl);
  function select(type) {
    for (const [key, button] of buttons) button.setAttribute("aria-pressed", String(key === type));
    rootEl.dataset.document = type;
  }
  rootEl.addEventListener("live-paper:document", (event) => select(event.detail?.document));
  select(viewer.docType ?? "manuscript");
  return { element: bar, select };
}

// src/scitex_live_paper/_django/static/live_paper/js/immersive.js
var IMMERSIVE = "data-stx-immersive";
var reasons = /* @__PURE__ */ new Set();
function setImmersive(reason, on) {
  if (on) reasons.add(reason);
  else reasons.delete(reason);
  const root2 = document.documentElement;
  if (reasons.size) root2.setAttribute(IMMERSIVE, [...reasons].sort().join(" "));
  else root2.removeAttribute(IMMERSIVE);
}
var TRAVEL = 24;
var TOP = 80;
var EDGE = 32;
function bindScrollImmersive(rootEl, isNarrow) {
  const paper = rootEl.querySelector(".lp-reader-document");
  if (!paper) return () => {
  };
  const phone = () => matchMedia("(pointer: coarse)").matches && isNarrow();
  const listeners = new AbortController();
  const { signal } = listeners;
  let last = paper.scrollTop;
  let travel = 0;
  let hidden = false;
  const show2 = (hide) => {
    if (hide === hidden) return;
    hidden = hide;
    setImmersive("scroll", hide);
  };
  paper.addEventListener("scroll", () => {
    const top = paper.scrollTop;
    const delta = top - last;
    last = top;
    if (!phone() || top < TOP) {
      travel = 0;
      show2(false);
      return;
    }
    if (delta < 0 && top >= paper.scrollHeight - paper.clientHeight - 1) return;
    if (Math.sign(delta) !== Math.sign(travel)) travel = 0;
    travel += delta;
    if (travel > TRAVEL) show2(true);
    else if (travel < -TRAVEL) show2(false);
  }, { passive: true, signal });
  window.addEventListener("pointerdown", (event) => {
    if (event.target.closest?.("button, a[href], input, select, summary, [role='tab']")) return;
    if (hidden && event.clientY <= EDGE) show2(false);
  }, { capture: true, signal });
  return () => {
    show2(false);
    listeners.abort();
  };
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-enlarge.js
var ENLARGED = "data-pdf-enlarged";
var HISTORY_KEY = "livePaperPdfEnlarged";
var ZOOM_KEYS = { __proto__: null, "+": "in", "=": "in", "-": "out", "0": "reset" };
var WHEEL_STEP = 40;
var PINCH_STEP = 1.2;
function bindPdfEnlarge(rootEl, viewer) {
  const paper = rootEl.querySelector(".lp-reader-document");
  if (!paper) return { isOpen: () => false, toggle() {
  }, destroy() {
  } };
  const sidebar = rootEl.querySelector("#live-paper-claims");
  const listeners = new AbortController();
  const { signal } = listeners;
  const isOpen = () => rootEl.hasAttribute(ENLARGED);
  let sidebarWasFocused = false;
  function show2(open2) {
    if (open2 === isOpen()) return;
    rootEl.toggleAttribute(ENLARGED, open2);
    setImmersive("full", open2);
    if (sidebar) {
      if (open2) {
        sidebarWasFocused = sidebar.hasAttribute("data-document-focused");
        sidebar.setAttribute("data-document-focused", "");
      } else {
        sidebar.toggleAttribute("data-document-focused", sidebarWasFocused);
      }
    }
    if (!open2 && viewer.manualZoom !== void 0) viewer.zoomAt("reset");
    paper.focus({ preventScroll: true });
  }
  function open() {
    if (isOpen()) return;
    if (!history.state?.[HISTORY_KEY]) {
      history.pushState({ ...history.state ?? {}, [HISTORY_KEY]: true }, "");
    }
    show2(true);
  }
  function close() {
    if (!isOpen()) return;
    if (history.state?.[HISTORY_KEY]) history.back();
    else show2(false);
  }
  const toggle = () => isOpen() ? close() : open();
  window.addEventListener("popstate", () => {
    if (isOpen() && !history.state?.[HISTORY_KEY]) show2(false);
  }, { signal });
  let claimShown = false;
  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape") claimShown = isOpen() && claimPaneShown(sidebar);
  }, { capture: true, signal });
  window.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !isOpen() || event.defaultPrevented || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea")) return;
    event.preventDefault();
    if (!claimShown) close();
    else if (claimPaneShown(sidebar)) closeClaimDetail(sidebar);
  }, { signal });
  const pane = paper.closest(".lp-manuscript-pane") ?? paper;
  window.addEventListener("keydown", (event) => {
    const action = ZOOM_KEYS[event.key];
    if (!action || event.defaultPrevented || !(event.ctrlKey || event.metaKey) || event.altKey || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
    const focus = document.activeElement;
    const elsewhere = focus && focus !== document.body && !pane.contains(focus);
    if (!isOpen() && elsewhere) return;
    event.preventDefault();
    viewer.zoomAt(action);
  }, { signal });
  window.addEventListener("keydown", (event) => {
    const key = event.key?.toLowerCase();
    if (key !== "f" && key !== "w" || event.defaultPrevented || event.repeat || event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
    const active = document.activeElement;
    if (!isOpen() && active && active !== document.body && !pane.contains(active)) return;
    event.preventDefault();
    if (key === "w") viewer.zoomAt("fit-width");
    else if (event.shiftKey) window.open(fullWindowUrl(), "_blank", "noopener");
    else toggle();
  }, { signal });
  let wheel = 0;
  paper.addEventListener("wheel", (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    wheel += event.deltaY;
    if (Math.abs(wheel) < WHEEL_STEP) return;
    viewer.zoomAt(wheel < 0 ? "in" : "out", { x: event.clientX, y: event.clientY });
    wheel = 0;
  }, { passive: false, signal });
  let pinch = null;
  paper.addEventListener("touchstart", (event) => {
    pinch = event.touches.length === 2 ? spread(event.touches) : null;
  }, { passive: true, signal });
  paper.addEventListener("touchmove", (event) => {
    if (!pinch || event.touches.length !== 2) return;
    event.preventDefault();
    const now = spread(event.touches);
    const ratio = now.distance / pinch.distance;
    if (ratio < PINCH_STEP && ratio > 1 / PINCH_STEP) return;
    viewer.zoomAt(ratio > 1 ? "in" : "out", now.center);
    pinch = now;
  }, { passive: false, signal });
  paper.addEventListener("touchend", () => {
    pinch = null;
  }, { signal });
  return {
    isOpen,
    toggle,
    destroy() {
      if (isOpen()) show2(false);
      listeners.abort();
    }
  };
}
function claimPaneShown(sidebar) {
  const selection = sidebar?.querySelector("#lp-selection-panel");
  return Boolean(selection && !sidebar.hidden && !sidebar.hasAttribute("data-document-focused") && !selection.hidden && selection.querySelector(".lp-claim-detail"));
}
function spread(touches) {
  const [a, b] = [touches[0], touches[1]];
  return {
    distance: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1,
    center: { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 }
  };
}
var FULL_WINDOW_PARAM = "lp_view";
function fullWindowUrl(href = location.href) {
  const url = new URL(href);
  url.searchParams.set(FULL_WINDOW_PARAM, "full");
  return url.href;
}
function bindOpenInNewWindow(rootEl, viewer) {
  const opened = new URL(location.href).searchParams.get(FULL_WINDOW_PARAM) === "full";
  if (opened && viewer.fullScreen && !viewer.fullScreen.isOpen()) viewer.fullScreen.toggle();
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-context-menu.js
function inReadersWords(ContextMenu) {
  return function WordedMenu(options) {
    return new ContextMenu({
      ...options,
      items: () => options.items()?.map((entry) => entry.label ? { ...entry, label: t(entry.label) } : entry),
      onOpen() {
        options.onOpen?.();
        document.querySelector(".rpdf-context-menu")?.setAttribute("aria-label", t("PDF page actions"));
      }
    });
  };
}
function bindPdfContextMenu2(ContextMenu, viewer, { commentOnPage, revealSidebar }) {
  const pdf = viewer.container;
  const stop = bindPdfContextMenu({
    ContextMenu: inReadersWords(ContextMenu),
    container: pdf,
    scrollContainer: pdf.closest(".lp-reader-document") || pdf,
    canOpen: () => viewer.loaded,
    // The zoom entries are the reader's own (below), not the provider's: its
    // "Fit width" names what is here "Fit page" (pdf-provider.js is a copy of
    // Rich PDF's and stays byte-identical, scripts/sync-rich-pdf.py).
    items(target, point) {
      const index = [...pdf.querySelectorAll(PAGE2)].indexOf(target.closest(PAGE2));
      const page = index >= 0 ? index + 1 : viewer.currentPage();
      if (!page) return [];
      const note2 = index >= 0 && viewer.noteTarget(page, point);
      const overlay = target.closest(".lp-rich-overlay");
      const entries = [];
      if (overlay) entries.push({ label: "View claim evidence", onSelect: () => {
        revealSidebar();
        overlay.click();
      } });
      entries.push({
        label: note2 ? "Add note here" : "Comment on this page",
        onSelect: () => commentOnPage(page, note2)
      });
      const fullScreen = viewer.fullScreen;
      if (fullScreen) {
        entries.push({
          label: fullScreen.isOpen() ? "Exit full screen" : "Full screen",
          shortcut: "F",
          onSelect: () => fullScreen.toggle()
        });
      }
      entries.push({
        label: "Open in new window",
        shortcut: "Shift + F",
        onSelect: () => window.open(fullWindowUrl(), "_blank", "noopener")
      });
      const claimsPane = pdf.closest("#live-paper-root")?._lpClaimsPane;
      if (claimsPane?.available()) {
        entries.push({
          label: claimsPane.isFolded() ? "Show claims pane" : "Hide claims pane",
          shortcut: "C",
          onSelect: () => claimsPane.toggle()
        });
      }
      const actions = readerActions(pdf.closest("#live-paper-root"));
      if (actions.length) entries.push({ kind: "divider" }, ...actions);
      const zoom = (action) => () => viewer.zoomAt(action, point);
      entries.push(
        { kind: "divider" },
        { label: "Zoom in", shortcut: "Ctrl + +", onSelect: zoom("in") },
        { label: "Zoom out", shortcut: "Ctrl + \u2212", onSelect: zoom("out") },
        { label: "Fit page", shortcut: "Ctrl + 0", onSelect: zoom("reset") },
        { label: "Fit width", shortcut: "W", onSelect: zoom("fit-width") }
      );
      return entries;
    }
  });
  const touch = new AbortController();
  bindLongPress(pdf, touch.signal);
  const relay = relayStatuses(pdf.closest("#live-paper-root"));
  return () => {
    touch.abort();
    relay?.disconnect();
    stop();
  };
}
var THEMES = ["auto", "light", "dark"];
var THEME_WORD = { auto: "PDF colours: match app", light: "PDF colours: light", dark: "PDF colours: dark" };
function lowerFirst(text2) {
  return /^[A-Z][a-z]/.test(text2) ? text2[0].toLowerCase() + text2.slice(1) : text2;
}
function readerActions(root2) {
  if (!root2) return [];
  const entries = [];
  const download = root2.querySelector(".lp-pdf-download:not([hidden])");
  if (download) {
    entries.push({ label: "Download PDF", onSelect: () => download.querySelector("#live-paper-download-pdf")?.click() });
    for (const control of download.querySelectorAll("a[data-single-file-download]:not([hidden]), a[data-bundle-download]:not([hidden]), button[data-pdf-export]")) {
      entries.push({
        label: t("Download {name}", { name: lowerFirst((control.querySelector(".lp-download-label") ?? control).textContent.trim()) }),
        disabled: control.disabled === true,
        onSelect: () => control.click()
      });
    }
  }
  const theme = root2.querySelector(".lp-pdf-theme-label:not([hidden]) .lp-pdf-theme");
  if (theme) {
    const next = THEMES[(THEMES.indexOf(theme.value) + 1) % THEMES.length];
    entries.push({
      label: THEME_WORD[next],
      onSelect: () => {
        theme.value = next;
        theme.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });
  }
  const share = root2.querySelector(".lp-share:not([hidden])");
  if (share) {
    entries.push({
      label: "Copy link",
      onSelect: () => share.querySelector("button").click()
    });
  }
  const repository = root2.querySelector(".lp-reader-actions > a.stx-button[href]");
  if (repository) {
    entries.push({ label: repository.textContent.trim(), onSelect: () => repository.click() });
  }
  return entries;
}
function relayStatuses(root2) {
  const toolbar = root2?.querySelector(".lp-reader-actions");
  if (!toolbar) return null;
  const said = /* @__PURE__ */ new WeakMap();
  const show2 = () => {
    for (const status of toolbar.querySelectorAll('[role="status"]')) {
      const text2 = status.textContent.trim();
      if (text2 && said.get(status) !== text2) note(root2, text2);
      said.set(status, text2);
    }
  };
  const observer = new MutationObserver(show2);
  observer.observe(toolbar, { childList: true, characterData: true, subtree: true });
  show2();
  return observer;
}
function note(root2, text2) {
  for (const earlier of root2.querySelectorAll(":scope > .lp-reader-note")) earlier.remove();
  const shown = document.createElement("p");
  shown.className = "lp-reader-note";
  shown.setAttribute("role", "status");
  shown.textContent = text2;
  root2.append(shown);
  setTimeout(() => shown.remove(), 2500);
}

// src/scitex_live_paper/_django/static/live_paper/js/re-review-badge.js
function renderReReviewBadge(rootEl, bundleInfoPayload) {
  if (!bundleInfoPayload || !bundleInfoPayload.re_review_badge) return;
  const badge = bundleInfoPayload.re_review_badge;
  if (!badge.status) return;
  const host = ensureReReviewBadgeHost(rootEl);
  host.innerHTML = "";
  const chip = document.createElement("div");
  chip.className = "lp-re-review-badge";
  chip.dataset.status = badge.status;
  const label = document.createElement("span");
  label.className = "lp-re-review-badge-label";
  label.textContent = "Re-review: " + badge.status;
  chip.appendChild(label);
  if (badge.reviewer) {
    const reviewer = document.createElement("span");
    reviewer.className = "lp-re-review-badge-reviewer";
    reviewer.textContent = " \xB7 by " + badge.reviewer;
    chip.appendChild(reviewer);
  }
  if (badge.last_reviewed_at) {
    const ts = document.createElement("span");
    ts.className = "lp-re-review-badge-ts";
    ts.textContent = " \xB7 " + badge.last_reviewed_at;
    chip.appendChild(ts);
  }
  if (badge.notes) {
    const notes = document.createElement("p");
    notes.className = "lp-re-review-badge-notes";
    notes.textContent = badge.notes;
    chip.appendChild(notes);
  }
  const logUrl = provenanceUrl(badge.log_url);
  if (logUrl) {
    const link2 = document.createElement("a");
    link2.className = "lp-re-review-badge-log";
    link2.href = logUrl;
    link2.target = "_blank";
    link2.rel = "noopener noreferrer";
    link2.textContent = "view re-review log \u2192";
    chip.appendChild(link2);
  }
  host.appendChild(chip);
}
function ensureReReviewBadgeHost(rootEl) {
  let host = document.getElementById("live-paper-re-review");
  if (!host) {
    host = document.createElement("section");
    host.id = "live-paper-re-review";
    host.className = "live-paper-re-review";
    rootEl.insertBefore(host, rootEl.firstChild);
  }
  return host;
}

// src/scitex_live_paper/_django/static/live_paper/js/event-log.js
function createEventLog() {
  return [];
}
function recordEvent(log, kind, payload) {
  const entry = {
    ts: (/* @__PURE__ */ new Date()).toISOString(),
    kind,
    payload: payload || {}
  };
  log.push(entry);
  return entry;
}
function bindEventLog(rootEl, log, meta) {
  const kinds = [
    "live-paper:claim",
    "live-paper:evidence-request",
    "live-paper:evidence-response"
  ];
  const handler = (event) => {
    recordEvent(log, event.type, event.detail || {});
  };
  for (const kind of kinds) {
    rootEl.addEventListener(kind, handler);
  }
  return () => {
    for (const kind of kinds) {
      rootEl.removeEventListener(kind, handler);
    }
  };
}

// src/scitex_live_paper/_django/static/live_paper/js/empty-state.js
var DEFAULT_TITLE = "No paper yet";
var DEFAULT_HELP = "Open a paper from your project to read it here.";
function isMissingPaper(reason) {
  return /no paper selected|bundle not found|bundle path|not pinned/i.test(
    String(reason || "")
  );
}
function isSameOriginPath(url) {
  const text2 = String(url || "");
  return text2.startsWith("/") && !text2.startsWith("//") && !text2.startsWith("/\\");
}
function emptyGuidance(rootEl) {
  const data = rootEl && rootEl.dataset || {};
  const url = data.emptyActionUrl || "";
  const label = data.emptyActionLabel || "";
  return {
    title: data.emptyTitle || "",
    actionLabel: label && isSameOriginPath(url) ? label : "",
    actionUrl: label && isSameOriginPath(url) ? url : ""
  };
}
function renderEmptyState(rootEl, reason) {
  const host = rootEl.querySelector(".live-paper-status") || rootEl;
  const guidance = emptyGuidance(rootEl);
  const panel = document.createElement("section");
  panel.className = "lp-empty-state";
  const title = document.createElement("h2");
  title.textContent = guidance.title || t(DEFAULT_TITLE);
  panel.appendChild(title);
  const detail = document.createElement("p");
  detail.className = "lp-empty-reason";
  detail.textContent = guidance.title ? String(reason || "") : t(DEFAULT_HELP);
  if (detail.textContent) panel.appendChild(detail);
  if (guidance.actionUrl) {
    const action = document.createElement("a");
    action.className = "stx-button stx-button--primary lp-empty-action";
    action.href = guidance.actionUrl;
    action.textContent = guidance.actionLabel;
    panel.appendChild(action);
  }
  host.appendChild(panel);
  return panel;
}

// src/scitex_live_paper/_django/static/live_paper/js/trace-banner.js
function reviewPacketUrl(apiBase) {
  return new URL("../review.json", new URL(apiBase, location.href)).href;
}
async function loadReviewPacket(apiBase) {
  try {
    const response = await fetch(
      withBundleContext(reviewPacketUrl(apiBase)),
      { headers: { Accept: "application/json" } }
    );
    if (response.ok) {
      const packet = await response.json();
      return { packet: packet?.counts ? packet : null, failure: null };
    }
    const failure2 = await requestError(response);
    return { packet: null, failure: response.status === 413 || failure2.retry ? failure2 : null };
  } catch {
    return { packet: null, failure: null };
  }
}
function providerLink(apiBase, packet) {
  if (!packet?.counts) return null;
  const link2 = document.createElement("a");
  link2.className = "lp-trace-summary";
  link2.href = withBundleContext(reviewPacketUrl(apiBase).replace(/review\.json$/, "review.txt"));
  const provider = packet.provider?.name;
  link2.textContent = typeof provider === "string" && provider ? t("{provider} calculation traces", { provider: `${provider[0].toUpperCase()}${provider.slice(1)}` }) : t("Calculation traces");
  return link2;
}
function renderTraceSummary(rootEl, apiBase, packet, claimsPayload, failure2 = null) {
  const banner = rootEl.querySelector("#live-paper-trace-status");
  if (!banner) return;
  const summary = claimSummaryElement(
    claimsPayload && claimsInText(claimsPayload.claims),
    claimsPayload?.legend,
    claimsPayload?.citations
  );
  if (!summary) return;
  const extras = [providerLink(apiBase, packet), selfProofElement(packet?.self_proof)];
  if (failure2) {
    const note2 = document.createElement("div");
    showRequestError(note2, failure2, () => rootEl.dispatchEvent(
      new CustomEvent("live-paper:evidence-updated")
    ));
    extras.push(note2.firstElementChild);
  }
  banner.replaceChildren(summary, ...extras.filter(Boolean));
  banner.hidden = false;
}
function selfProofElement(receipt) {
  if (!receipt?.claims || !receipt.date) return null;
  const line = document.createElement("span");
  line.className = "lp-trace-self-proof";
  line.dataset.verdict = receipt.verdict;
  if (receipt.verdict === "FAIL") {
    const first = receipt.failures?.[0] ?? "no failure detail recorded";
    line.textContent = t("self-proof FAILED on {date}: {first}", { date: receipt.date, first });
  } else {
    const { ok, committed } = receipt.claims;
    line.textContent = t("self-proof: {ok}/{committed} claims re-derived from a fresh checkout on {date}", { ok, committed, date: receipt.date });
  }
  const commit = receipt.source?.commit;
  if (commit) {
    const ref = receipt.source.ref ? ` (${receipt.source.ref})` : "";
    line.title = `commit ${commit.slice(0, 7)}${ref}`;
  }
  return line;
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-navigation.js
function createClaimEvidence(claims, packet) {
  const known = new Set(claims.map((claim) => claim.claim_id));
  const evidence = {
    index: evidenceIndex(packet),
    reading: readingOrder(claims),
    inspection: [],
    ordered: claims,
    update(next) {
      const index = evidenceIndex(next);
      evidence.index.clear();
      for (const [id, entry] of index) evidence.index.set(id, entry);
      evidence.inspection = inspectionOrder(next).filter((id) => known.has(id));
      evidence.ordered = listOrder(claims, evidence.index);
    }
  };
  evidence.update(packet);
  return evidence;
}
function bindClaimDeepLinks(ids, open) {
  const fromHash = () => {
    const id = claimIdFromHash(location.hash, ids);
    if (id !== null) open(id);
    return id;
  };
  window.addEventListener("hashchange", fromHash);
  return {
    openFromHash: fromHash,
    record(id) {
      if (claimIdFromHash(location.hash, ids) === id) return;
      history.replaceState(history.state, "", claimHash(id));
    }
  };
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-legend.js
var GROUPS3 = ["verified", "suspect", "failed", "exception"];
var HEX = /^#?([0-9a-f]{6})$/i;
var ICON = /^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+={0,2}$/;
function applyClaimLegend(rootEl, legend) {
  const palette = legend?.display_palette ?? {};
  const statuses = Array.isArray(legend?.statuses) ? legend.statuses : [];
  for (const group of GROUPS3) {
    const entry = statuses.find((item) => item?.status === group);
    const hex = HEX.exec(String(palette[group] ?? entry?.color ?? ""))?.[1];
    if (hex) rootEl.style.setProperty(`--lp-group-${group}`, "#" + hex);
    const label = typeof entry?.label === "string" ? entry.label.trim() : "";
    const row = rootEl.querySelector(`.lp-claim-legend li[data-group="${group}"] > span:last-child`);
    if (row && label) row.textContent = label.charAt(0).toUpperCase() + label.slice(1);
  }
  applyAttribution(rootEl.querySelector(".lp-claim-legend ul"), legend?.attribution);
}
function applyAttribution(listEl, attribution) {
  if (!listEl) return;
  listEl.querySelector(".lp-claim-legend-attribution")?.remove();
  const text2 = typeof attribution?.text === "string" ? attribution.text.trim() : "";
  if (!text2) return;
  const item = document.createElement("li");
  item.className = "lp-claim-legend-attribution";
  const url = typeof attribution.url === "string" && /^https:\/\//.test(attribution.url) ? attribution.url : "";
  const label = document.createElement(url ? "a" : "span");
  const icon = typeof attribution.icon === "string" && ICON.test(attribution.icon) ? attribution.icon : "";
  if (icon) {
    const mark = document.createElement("span");
    mark.className = "lp-claim-legend-attribution-icon";
    mark.setAttribute("aria-hidden", "true");
    mark.style.setProperty("--lp-attribution-icon", `url("${icon}")`);
    label.append(mark);
  }
  const credit = /^Provenance marks provided by (.+)$/.exec(text2);
  label.append(credit ? t("Provenance marks provided by {tool}", { tool: credit[1] }) : text2);
  if (url) {
    label.href = url;
    label.target = "_blank";
    label.rel = "noopener noreferrer";
  }
  item.append(label);
  const address = typeof attribution.address === "string" ? attribution.address.trim() : "";
  if (address) {
    const small = document.createElement("span");
    small.className = "lp-claim-legend-attribution-address";
    small.textContent = address;
    item.append(" ", small);
  }
  listEl.append(item);
}

// src/scitex_live_paper/_django/static/live_paper/js/claim-supports.js
var SVG = "http://www.w3.org/2000/svg";
var STATE_WORD = {
  supported: "holds",
  not_supported: "fails",
  not_checkable: "cannot be checked",
  no_evidence_graph: "has no evidence",
  declared_exception: "declared by hand"
};
var NOW = {
  verified: "supported",
  changed: "not_supported",
  failed: "not_supported",
  exception: "declared_exception"
};
function withPresent(list) {
  return list.map((support) => {
    if (support.state === "not_supported") return support;
    const group = support.kind === "claim" ? groupOf(support.id) : null;
    return group ? { ...support, state: NOW[group] ?? "not_checkable" } : support;
  });
}
var LINGER_MS = 600;
function bindClaimSupports(rootEl, viewer, apiBase) {
  const pdf = viewer.container;
  const pane = pdf.closest(".lp-reader-document") || pdf;
  let supports = {};
  let shown = null;
  let pinned = null;
  let leaving = 0;
  let frame = 0;
  const layer = document.createElement("div");
  layer.className = "lp-support-layer";
  layer.hidden = true;
  const svg = document.createElementNS(SVG, "svg");
  svg.classList.add("lp-support-spines");
  svg.setAttribute("aria-hidden", "true");
  const tip = document.createElement("p");
  tip.className = "lp-support-tip";
  layer.append(svg, tip);
  rootEl.append(layer);
  fetch(withBundleContext(apiBase + "claim-supports"), { credentials: "same-origin" }).then((response) => response.ok ? response.json() : { supports: {} }).then((data) => {
    supports = data?.supports || {};
  }).catch(() => {
    supports = {};
  }).finally(() => {
    window.__lpSupportsReady = true;
  });
  pdf.addEventListener("pointerover", (event) => {
    if (event.pointerType === "touch") return;
    const id = event.target.closest?.(".lp-rich-overlay")?.dataset.overlayId;
    if (id && supports[id]) {
      clearTimeout(leaving);
      show2(id);
    }
  });
  pdf.addEventListener("pointerout", (event) => {
    const from = event.target.closest?.(".lp-rich-overlay");
    if (!from || from.contains(event.relatedTarget) || from.dataset.overlayId !== shown) return;
    if (pinned !== shown) schedule();
  });
  rootEl.addEventListener("live-paper:claim", (event) => {
    const id = event.detail?.id;
    if (event.detail?.preview) return;
    pinned = id && supports[id] ? id : null;
    if (pinned) {
      show2(pinned);
      setTimeout(redraw, 350);
    } else if (shown) clear();
  });
  pane.addEventListener("scroll", redraw, { passive: true });
  window.addEventListener("resize", redraw);
  new ResizeObserver(redraw).observe(pane);
  function schedule() {
    clearTimeout(leaving);
    leaving = setTimeout(() => {
      if (pinned) show2(pinned);
      else clear();
    }, LINGER_MS);
  }
  function redraw() {
    if (!shown) return;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => shown && draw(shown));
  }
  function show2(id) {
    shown = id;
    draw(id);
  }
  function clear() {
    shown = null;
    layer.hidden = true;
    svg.replaceChildren();
    for (const chip of layer.querySelectorAll(".lp-support-chip")) chip.remove();
    for (const lit of pdf.querySelectorAll(".lp-support-lit")) {
      lit.classList.remove("lp-support-lit");
      delete lit.dataset.supportState;
    }
  }
  function draw(id) {
    clear();
    shown = id;
    const view = pane.getBoundingClientRect();
    const from = onView(id, view)[0];
    if (!from) return;
    layer.hidden = false;
    Object.assign(layer.style, {
      left: view.left + "px",
      top: view.top + "px",
      width: view.width + "px",
      height: view.height + "px"
    });
    svg.setAttribute("viewBox", `0 0 ${view.width} ${view.height}`);
    const start = centre(from, view);
    const away = /* @__PURE__ */ new Map();
    const unmarked = [];
    const list = withPresent(supports[id]);
    for (const support of list) {
      if (support.kind !== "claim") {
        unmarked.push(support);
        continue;
      }
      const marks = onView(support.id, view);
      if (marks.length) {
        for (const mark of marks) {
          mark.classList.add("lp-support-lit");
          mark.dataset.supportState = support.state || "unknown";
        }
        line(start, nearest(marks[0], start, view), support);
      } else {
        const page = pageOf(support.id);
        if (page) (away.get(page) || away.set(page, []).get(page)).push(support);
        else unmarked.push(support);
      }
    }
    chips(away, start, view);
    tip.hidden = pinned === id;
    if (tip.hidden) return;
    tip.textContent = describe(list, unmarked);
    placeTip(onView(id, view), view);
  }
  function onView(id, view) {
    return [...pdf.querySelectorAll(`.lp-rich-overlay[data-overlay-id="${CSS.escape(id)}"]`)].filter((mark) => {
      const box = mark.getBoundingClientRect();
      return box.height > 0 && box.bottom > view.top && box.top < view.bottom;
    });
  }
  function pageOf(id) {
    const claim = viewer.claims.find((item) => item.claim_id === id);
    const anchor = anchorIn(claim, viewer.docType ?? "manuscript");
    return Number.isInteger(anchor?.page) ? anchor.page : null;
  }
  function line(a, b, support, dashed = false) {
    const element2 = document.createElementNS(SVG, "line");
    element2.setAttribute("x1", a.x);
    element2.setAttribute("y1", a.y);
    element2.setAttribute("x2", b.x);
    element2.setAttribute("y2", b.y);
    element2.dataset.support = support.id;
    element2.dataset.state = support.state || "unknown";
    if (dashed) element2.classList.add("lp-support-away");
    svg.append(element2);
  }
  function chips(away, start, view) {
    const current = viewer.currentPage?.() ?? 1;
    const lanes = { top: 0, bottom: 0 };
    for (const [page, list] of [...away].sort((a, b) => a[0] - b[0])) {
      const side = page < current ? "top" : "bottom";
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "lp-support-chip";
      chip.dataset.side = side;
      const failed = list.some((s) => s.state === "not_supported");
      chip.dataset.state = failed ? "not_supported" : list[0].state || "unknown";
      chip.textContent = list.length > 1 ? `p. ${page} \xD7${list.length}` : `p. ${page}`;
      chip.title = list.map((s) => `${s.id} ${STATE_WORD[s.state] ? t(STATE_WORD[s.state]) : ""}`.trim()).join(", ");
      const x = Math.min(view.width - 64, Math.max(8, start.x - 24 + lanes[side] * 68));
      chip.style.left = x + "px";
      lanes[side] += 1;
      chip.addEventListener("pointerenter", () => clearTimeout(leaving));
      chip.addEventListener("pointerleave", () => {
        if (!pinned) schedule();
      });
      chip.addEventListener("click", () => {
        const claim = viewer.claims.find((item) => item.claim_id === list[0].id);
        viewer.navigation.goTo({ page, bbox: anchorIn(claim, viewer.docType ?? "manuscript")?.bbox });
        pinned = shown;
      });
      layer.append(chip);
      line(start, { x: x + 24, y: side === "top" ? 14 : view.height - 14 }, { ...list[0], state: chip.dataset.state }, true);
    }
  }
  function describe(list, unmarked) {
    const failed = list.filter((s) => s.state === "not_supported").map((s) => s.id);
    const claims = list.filter((s) => s.kind === "claim").length;
    return [
      claims && t(claims === 1 ? "Rests on {n} claim" : "Rests on {n} claims", { n: claims }),
      failed.length && t("fails: {names}", { names: failed.join(", ") }),
      unmarked.length && t("not marked in the paper: {names}", { names: unmarked.map((s) => s.id).join(", ") })
    ].filter(Boolean).join(" \xB7 ");
  }
  function placeTip(marks, view) {
    const boxes = marks.map((mark) => mark.getBoundingClientRect());
    const top = Math.min(...boxes.map((box) => box.top)) - view.top;
    const bottom = Math.max(...boxes.map((box) => box.bottom)) - view.top;
    tip.style.left = "0px";
    const left = Math.min(view.width - tip.offsetWidth - 4, boxes[0].left - view.left);
    tip.style.left = Math.max(4, left) + "px";
    tip.style.top = (top > tip.offsetHeight + 12 ? top - tip.offsetHeight - 8 : bottom + 8) + "px";
  }
}
function centre(element2, view) {
  const box = element2.getBoundingClientRect();
  return { x: box.left + box.width / 2 - view.left, y: box.top + box.height / 2 - view.top };
}
function nearest(element2, start, view) {
  const box = element2.getBoundingClientRect();
  return {
    x: Math.max(box.left - view.left, Math.min(start.x, box.right - view.left)),
    y: Math.max(box.top - view.top, Math.min(start.y, box.bottom - view.top))
  };
}

// src/scitex_live_paper/_django/static/live_paper/js/claims-pane-resize.js
var STORAGE_KEY = "livePaper.claimsWidth";
var MIN = 240;
var PAPER_SHARE = 0.4;
var STEP = 24;
function bindClaimsPaneResize(rootEl, fold) {
  const pane = rootEl.querySelector("#live-paper-claims");
  const workspace = rootEl.querySelector(".lp-reader-workspace");
  if (!pane || !workspace) return null;
  const edge = document.createElement("div");
  edge.className = "lp-claims-resize";
  edge.setAttribute("role", "separator");
  edge.setAttribute("aria-orientation", "vertical");
  edge.setAttribute("aria-controls", pane.id);
  edge.setAttribute("aria-label", t("Claims pane width"));
  edge.tabIndex = 0;
  edge.title = t("Drag to resize the claims pane (double-click: default width)");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lp-claims-edge-fold";
  button.setAttribute("aria-controls", pane.id);
  button.setAttribute("aria-label", t("Hide claims pane"));
  button.title = t("Hide claims pane") + " (C)";
  button.addEventListener("click", () => fold());
  edge.append(button);
  pane.after(edge);
  const place = () => {
    edge.style.insetInlineStart = pane.offsetLeft - 7 + "px";
    edge.style.insetBlockStart = pane.offsetTop + "px";
    edge.style.blockSize = pane.offsetHeight + "px";
  };
  const max = () => Math.max(MIN, workspace.clientWidth * (1 - PAPER_SHARE));
  function apply(width, remember) {
    if (width == null) {
      workspace.style.removeProperty("--lp-claims-width");
      pane.removeAttribute("data-width");
      edge.removeAttribute("aria-valuenow");
      if (remember) store(null);
      return;
    }
    const px = Math.round(Math.min(max(), Math.max(MIN, width)));
    workspace.style.setProperty("--lp-claims-width", px + "px");
    pane.setAttribute("data-width", String(px));
    edge.setAttribute("aria-valuenow", String(px));
    edge.setAttribute("aria-valuemin", String(MIN));
    edge.setAttribute("aria-valuemax", String(Math.round(max())));
    if (remember) store(px);
  }
  const saved = Number(read());
  if (saved > 0) apply(saved, false);
  const usable = () => !pane.hidden && !pane.hasAttribute("data-pane-folded") && !isNarrowReader(rootEl);
  let drag = null;
  edge.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || event.target.closest("button") || !usable()) return;
    event.preventDefault();
    drag = { id: event.pointerId, right: pane.getBoundingClientRect().right };
    edge.setPointerCapture(event.pointerId);
    rootEl.setAttribute("data-claims-resizing", "");
  });
  edge.addEventListener("pointermove", (event) => {
    if (drag?.id !== event.pointerId) return;
    apply(drag.right - event.clientX, false);
  });
  const end = () => {
    if (!drag) return;
    drag = null;
    rootEl.removeAttribute("data-claims-resizing");
    const width = Number(pane.getAttribute("data-width"));
    if (width > 0) store(width);
  };
  edge.addEventListener("lostpointercapture", end);
  edge.addEventListener("pointerup", end);
  edge.addEventListener("dblclick", (event) => {
    if (!event.target.closest("button")) apply(null, true);
  });
  edge.addEventListener("keydown", (event) => {
    if (event.target !== edge || !usable() || !["ArrowLeft", "ArrowRight", "Home"].includes(event.key)) return;
    event.preventDefault();
    if (event.key === "Home") return apply(null, true);
    const now = pane.getBoundingClientRect().width;
    apply(now + (event.key === "ArrowLeft" ? STEP : -STEP), true);
  });
  const observer = new ResizeObserver(() => {
    const width = Number(pane.getAttribute("data-width"));
    if (width > 0 && width > max()) apply(width, false);
    place();
  });
  observer.observe(workspace);
  observer.observe(pane);
  new MutationObserver(() => requestAnimationFrame(place)).observe(pane, { attributes: true, attributeFilter: ["data-pane-folded", "hidden"] });
  place();
  return { apply, place };
}
function read() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
function store(value) {
  try {
    if (value == null) localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, String(value));
  } catch {
  }
}

// src/scitex_live_paper/_django/static/live_paper/js/claims-pane.js
var FOLDED = "data-pane-folded";
var STORAGE_KEY2 = "livePaper.claimsPane";
function bindClaimsPane(rootEl) {
  const pane = rootEl.querySelector("#live-paper-claims");
  if (!pane) return null;
  const tab = document.createElement("button");
  tab.type = "button";
  tab.className = "lp-claims-fold";
  tab.setAttribute("aria-controls", pane.id);
  tab.title = t("Claims pane") + " (C)";
  pane.prepend(tab);
  const isFolded = () => pane.hasAttribute(FOLDED);
  function show2(folded, remember) {
    pane.toggleAttribute(FOLDED, folded);
    tab.setAttribute("aria-expanded", String(!folded));
    tab.setAttribute("aria-label", t(folded ? "Show claims pane" : "Hide claims pane"));
    const label = document.createElement("span");
    label.textContent = t("Claims");
    tab.replaceChildren(...folded ? [label] : []);
    if (remember) store2(folded ? "folded" : "open");
  }
  const toggle = () => show2(!isFolded(), true);
  show2(read2() === "folded", false);
  tab.addEventListener("click", toggle);
  rootEl.addEventListener("live-paper:claim", (event) => {
    if (!event.detail?.preview && isFolded()) show2(false, false);
  });
  window.addEventListener("keydown", (event) => {
    if (event.key?.toLowerCase() !== "c" || event.defaultPrevented || event.repeat || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.isComposing) return;
    if (event.target?.closest?.("input, select, textarea, [contenteditable]:not([contenteditable=false])")) return;
    if (pane.hidden || isNarrowReader(rootEl)) return;
    event.preventDefault();
    toggle();
  });
  bindClaimsPaneResize(rootEl, () => show2(true, true));
  const api = { isFolded, toggle, available: () => !pane.hidden && !isNarrowReader(rootEl) };
  rootEl._lpClaimsPane = api;
  return api;
}
function read2() {
  try {
    return localStorage.getItem(STORAGE_KEY2);
  } catch {
    return null;
  }
}
function store2(value) {
  try {
    localStorage.setItem(STORAGE_KEY2, value);
  } catch {
  }
}

// src/scitex_live_paper/_django/static/live_paper/js/pdf-full-screen-button.js
var ENLARGED2 = "data-pdf-enlarged";
function bindFullScreenButton(rootEl, viewer) {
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
    if (!open && document.fullscreenElement) document.exitFullscreen().catch(() => {
    });
  };
  new MutationObserver(sync).observe(rootEl, { attributes: true, attributeFilter: [ENLARGED2] });
  sync();
  button.addEventListener("click", () => {
    if (fullScreen.isOpen()) {
      fullScreen.toggle();
      return;
    }
    fullScreen.toggle();
    const page = document.documentElement;
    if (document.fullscreenEnabled && !document.fullscreenElement && page.requestFullscreen) {
      page.requestFullscreen({ navigationUI: "hide" }).catch(() => {
      });
    }
  });
  return button;
}

// src/scitex_live_paper/_django/static/live_paper/js/live-triggers.js
var DEFAULT_TRIGGERS = ["open", "visible", "focus", "button"];
var LABELS3 = {
  en: { recheck: "Re-check", checking: "Checking\u2026", checked: (time) => `Checked ${time}` },
  ja: { recheck: "\u518D\u78BA\u8A8D", checking: "\u78BA\u8A8D\u4E2D\u2026", checked: (time) => `\u6700\u7D42\u78BA\u8A8D ${time}` }
};
var CHOICES = [
  "Comparing the records",
  "Comparing with the source",
  "Running it again",
  "Running it again in a clean environment"
];
function labels(node) {
  const lang = node?.closest?.("[lang]")?.getAttribute("lang") || document.documentElement.lang || navigator.language || "en";
  return LABELS3[lang.toLowerCase().startsWith("ja") ? "ja" : "en"];
}
function parseTriggers(list) {
  const names = Array.isArray(list) ? list : DEFAULT_TRIGGERS;
  const parsed = { open: false, visible: false, focus: false, button: false, intervalMs: 0 };
  for (const raw of names) {
    const name = String(raw).trim().toLowerCase();
    if (name === "manual") parsed.button = true;
    else if (name in parsed && name !== "intervalMs") parsed[name] = true;
    else if (name.startsWith("interval")) {
      const seconds = Number(name.split(":")[1] || 30);
      if (Number.isFinite(seconds) && seconds >= 5) parsed.intervalMs = seconds * 1e3;
    }
  }
  return parsed;
}
function levelSelect(rootEl, allowed) {
  const select = document.createElement("select");
  select.className = "lp-live-recheck-level";
  for (let level = 1; level <= 4; level += 1) {
    const option = document.createElement("option");
    option.value = String(level);
    const open = allowed.includes(level);
    option.disabled = !open;
    option.textContent = t(CHOICES[level - 1], {}, rootEl) + (open ? "" : " " + t("(coming soon)", {}, rootEl));
    select.append(option);
  }
  select.value = String(Math.max(...allowed.filter((n) => n <= 2), 1));
  const label = document.createElement("label");
  label.className = "lp-live-recheck-kind";
  const name = document.createElement("span");
  name.textContent = t("Check by", {}, rootEl);
  label.append(name, select);
  return { label, select };
}
function recheckRow(rootEl, check, allowed) {
  let row = rootEl.querySelector("#live-paper-live-recheck");
  if (row) return row;
  const t2 = labels(rootEl);
  row = document.createElement("div");
  row.id = "live-paper-live-recheck";
  row.className = "lp-live-recheck";
  const { label, select } = levelSelect(rootEl, allowed);
  const button = document.createElement("button");
  button.type = "button";
  button.className = "stx-button lp-live-recheck-button";
  button.textContent = t2.recheck;
  const when = document.createElement("span");
  when.className = "lp-live-recheck-when";
  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = labels(rootEl).checking;
    try {
      await check({ force: true, level: Number(select.value) });
    } finally {
      button.disabled = false;
      button.textContent = labels(rootEl).recheck;
    }
  });
  row.append(label, button, when);
  const panel = rootEl.querySelector("#lp-all-claims-panel");
  if (panel) panel.insertBefore(row, panel.firstChild);
  else rootEl.append(row);
  return row;
}
function markChecked(rootEl, checkedAt) {
  const when = rootEl.querySelector("#live-paper-live-recheck .lp-live-recheck-when");
  if (!when || !checkedAt) return;
  when.textContent = labels(rootEl).checked(localClock(checkedAt, rootEl));
}
function bindTriggers(rootEl, check, triggers) {
  const stops = [];
  const whenVisible = () => {
    if (!document.hidden) void check();
  };
  if (triggers.visible) {
    document.addEventListener("visibilitychange", whenVisible);
    stops.push(() => document.removeEventListener("visibilitychange", whenVisible));
  }
  if (triggers.focus) {
    window.addEventListener("focus", whenVisible);
    stops.push(() => window.removeEventListener("focus", whenVisible));
  }
  if (triggers.intervalMs) {
    const timer = setInterval(whenVisible, triggers.intervalMs);
    stops.push(() => clearInterval(timer));
  }
  if (triggers.button) {
    const row = recheckRow(rootEl, check, triggers.levels ?? [1, 2]);
    stops.push(() => row.remove());
  }
  return () => stops.forEach((stop) => stop());
}

// src/scitex_live_paper/_django/static/live_paper/js/live-status.js
var MESSAGES2 = {
  en: {
    value_mismatch: "Value differs",
    changed: (files2) => `Changed since the record: ${files2}`,
    affected: (n, total) => `${n} of ${total} claims rest on ${n === 1 ? "it" : "this"} and need to be calculated again:`,
    mismatches: (n) => `${n} number${n === 1 ? "" : "s"} no longer agree${n === 1 ? "s" : ""} with the source:`,
    all: (n, time) => `All ${n} claims: the files they rest on are unchanged since the record (${time}).`,
    parts: {
      changed: (n) => `${n} changed since the record`,
      verified: (n) => `${n} unchanged since the record`,
      checking: (n) => `${n} being checked\u2026`,
      recorded: (n, day) => `${n} as of the record${day ? ` of ${day}` : ""}, because files behind them cannot be read here`,
      unchecked: (n, why) => `${n} not checked${why ? ` (${why})` : ""}`,
      failed: (n) => `${n} did not match when the paper was made`,
      suspect: (n) => `${n} not confirmed when the paper was made`,
      exception: (n) => `${n} declared by the author as outside the check`
    },
    notPublished: (n) => `of all these, ${n} ${n === 1 ? "rests" : "rest"} on files that are not published`,
    held: (n) => `for ${n} as of the record, the result file was read again now and holds the value`,
    why: {
      missing: "a file is missing",
      too_large: "a file is too large",
      unreadable: "a file cannot be read",
      outside: "a file lies outside the project",
      external: "a file lies outside the project",
      no_hash: "the record holds no hash of a file",
      not_included: "a file is not included in this copy",
      no_report: "the paper holds no record of the files",
      no_path: "the record names no file",
      outdated: "the record of the files belongs to another version"
    },
    line: (parts, time) => parts.join("; ") + ` (${time}).`,
    update: (n) => `New numbers are available: ${n} source${n === 1 ? "" : "s"} changed in the project.`,
    hash: (from, to) => `content ${from} \u2192 ${to}`,
    removed: "removed from the project",
    value: (stated, source) => `stated ${stated}, source ${source}`,
    rebuild: "Rebuild",
    rebuilding: "Requesting\u2026",
    requested: "Rebuild requested. It is made as a new version; this one stays as it is.",
    failed: "The rebuild could not be requested.",
    unanswered: (time) => time ? `The re-check gave no answer. These are the states of ${time}.` : "The live check gave no answer. These are the states of the time of writing."
  },
  ja: {
    value_mismatch: "\u6570\u5024\u304C\u4E00\u81F4\u3057\u306A\u3044",
    changed: (files2) => `\u8A18\u9332\u306E\u3042\u3068\u306B\u5909\u308F\u3063\u305F\u30D5\u30A1\u30A4\u30EB\uFF1A${files2}`,
    affected: (n, total) => `${total}\u4EF6\u306E\u3046\u3061 ${n}\u4EF6\u304C\u3053\u308C\u3092\u6839\u62E0\u306B\u3057\u3066\u3044\u307E\u3059\u3002\u3082\u3046\u4E00\u5EA6\u8A08\u7B97\u304C\u5FC5\u8981\u3067\u3059\uFF1A`,
    mismatches: (n) => `\u5143\u8CC7\u6599\u306E\u5024\u3068\u5408\u308F\u306A\u304F\u306A\u3063\u305F\u6570\u5024\uFF08${n}\u4EF6\uFF09\uFF1A`,
    all: (n, time) => `${n}\u4EF6\u3059\u3079\u3066\u3001\u6839\u62E0\u306E\u30D5\u30A1\u30A4\u30EB\u306F\u8A18\u9332\u306E\u3042\u3068\u5909\u308F\u3063\u3066\u3044\u307E\u305B\u3093\uFF08${time}\uFF09`,
    parts: {
      changed: (n) => `${n}\u4EF6\u306F\u3001\u8A18\u9332\u306E\u3042\u3068\u306B\u6839\u62E0\u306E\u30D5\u30A1\u30A4\u30EB\u304C\u5909\u308F\u3063\u3066\u3044\u307E\u3059`,
      verified: (n) => `${n}\u4EF6\u306F\u3001\u8A18\u9332\u306E\u3042\u3068\u5909\u308F\u3063\u3066\u3044\u307E\u305B\u3093`,
      checking: (n) => `${n}\u4EF6\u3092\u78BA\u8A8D\u4E2D\u2026`,
      recorded: (n, day) => `${n}\u4EF6\u306F\u3001${day ? `${day} \u306E` : ""}\u8A18\u9332\u306E\u3068\u304A\u308A\u3067\u3059\uFF08\u6839\u62E0\u306E\u30D5\u30A1\u30A4\u30EB\u3092\u3053\u3053\u3067\u306F\u8AAD\u3081\u306A\u3044\u305F\u3081\u3001\u3044\u307E\u306F\u78BA\u8A8D\u3057\u3066\u3044\u307E\u305B\u3093\uFF09`,
      unchecked: (n, why) => `${n}\u4EF6\u306F\u3001\u78BA\u8A8D\u3067\u304D\u3066\u3044\u307E\u305B\u3093${why ? `\uFF08${why}\uFF09` : ""}`,
      failed: (n) => `${n}\u4EF6\u306F\u3001\u8AD6\u6587\u3092\u4F5C\u3063\u305F\u3068\u304D\u306E\u78BA\u8A8D\u3067\u4E00\u81F4\u3057\u3066\u3044\u307E\u305B\u3093`,
      suspect: (n) => `${n}\u4EF6\u306F\u3001\u8AD6\u6587\u3092\u4F5C\u3063\u305F\u3068\u304D\u306B\u78BA\u304B\u3081\u3089\u308C\u3066\u3044\u307E\u305B\u3093`,
      exception: (n) => `${n}\u4EF6\u306F\u3001\u8457\u8005\u306E\u7533\u544A\u306B\u3088\u308A\u78BA\u8A8D\u306E\u5BFE\u8C61\u5916\u3067\u3059`
    },
    notPublished: (n) => `\u3053\u306E\u3046\u3061${n}\u4EF6\u306F\u3001\u516C\u958B\u3057\u3066\u3044\u306A\u3044\u30D5\u30A1\u30A4\u30EB\u306B\u57FA\u3065\u3044\u3066\u3044\u307E\u3059`,
    held: (n) => `\u8A18\u9332\u306E\u3068\u304A\u308A\u3068\u3057\u305F\u3046\u3061${n}\u4EF6\u306F\u3001\u7D50\u679C\u306E\u30D5\u30A1\u30A4\u30EB\u3092\u3044\u307E\u8AAD\u307F\u76F4\u3057\u3001\u5024\u3068\u4E00\u81F4\u3057\u307E\u3057\u305F`,
    why: {
      missing: "\u30D5\u30A1\u30A4\u30EB\u304C\u898B\u3064\u304B\u308A\u307E\u305B\u3093",
      too_large: "\u30D5\u30A1\u30A4\u30EB\u304C\u5927\u304D\u3059\u304E\u307E\u3059",
      unreadable: "\u30D5\u30A1\u30A4\u30EB\u3092\u8AAD\u3081\u307E\u305B\u3093",
      outside: "\u30D5\u30A1\u30A4\u30EB\u304C\u30D7\u30ED\u30B8\u30A7\u30AF\u30C8\u306E\u5916\u306B\u3042\u308A\u307E\u3059",
      external: "\u30D5\u30A1\u30A4\u30EB\u304C\u30D7\u30ED\u30B8\u30A7\u30AF\u30C8\u306E\u5916\u306B\u3042\u308A\u307E\u3059",
      no_hash: "\u30D5\u30A1\u30A4\u30EB\u306E\u4E2D\u8EAB\u306E\u8A18\u9332\u304C\u3042\u308A\u307E\u305B\u3093",
      not_included: "\u30D5\u30A1\u30A4\u30EB\u304C\u3053\u306E\u516C\u958B\u7248\u306B\u542B\u307E\u308C\u307E\u305B\u3093",
      no_report: "\u6839\u62E0\u306E\u30D5\u30A1\u30A4\u30EB\u306E\u8A18\u9332\u304C\u8AD6\u6587\u306B\u3042\u308A\u307E\u305B\u3093",
      no_path: "\u3069\u306E\u30D5\u30A1\u30A4\u30EB\u304B\u3089\u6765\u305F\u304B\u306E\u8A18\u9332\u304C\u3042\u308A\u307E\u305B\u3093",
      outdated: "\u6839\u62E0\u306E\u30D5\u30A1\u30A4\u30EB\u306E\u8A18\u9332\u304C\u3001\u5225\u306E\u7248\u306E\u3082\u306E\u3067\u3059"
    },
    line: (parts, time) => parts.join("\u3001") + `\uFF08${time}\uFF09`,
    update: (n) => `\u65B0\u3057\u3044\u6570\u5024\u304C\u3042\u308A\u307E\u3059\uFF08\u5143\u8CC7\u6599 ${n}\u4EF6\u304C\u66F4\u65B0\u3055\u308C\u307E\u3057\u305F\uFF09`,
    hash: (from, to) => `\u5185\u5BB9 ${from} \u2192 ${to}`,
    removed: "\u30D7\u30ED\u30B8\u30A7\u30AF\u30C8\u304B\u3089\u524A\u9664\u3055\u308C\u307E\u3057\u305F",
    value: (stated, source) => `\u8A18\u4E8B ${stated}\u3001\u5143\u8CC7\u6599 ${source}`,
    rebuild: "\u4F5C\u308A\u76F4\u3059",
    rebuilding: "\u4F9D\u983C\u4E2D\u2026",
    requested: "\u4F5C\u308A\u76F4\u3057\u3092\u4F9D\u983C\u3057\u307E\u3057\u305F\u3002\u65B0\u3057\u3044\u7248\u3068\u3057\u3066\u4F5C\u3089\u308C\u3001\u3053\u306E\u7248\u306F\u305D\u306E\u307E\u307E\u6B8B\u308A\u307E\u3059\u3002",
    failed: "\u4F5C\u308A\u76F4\u3057\u3092\u4F9D\u983C\u3067\u304D\u307E\u305B\u3093\u3067\u3057\u305F\u3002",
    unanswered: (time) => time ? `\u518D\u78BA\u8A8D\u3067\u304D\u307E\u305B\u3093\u3067\u3057\u305F\u3002${time} \u6642\u70B9\u306E\u72B6\u614B\u3067\u3059\u3002` : "\u518D\u78BA\u8A8D\u3067\u304D\u307E\u305B\u3093\u3067\u3057\u305F\u3002\u8A18\u4E8B\u3092\u4F5C\u3063\u305F\u6642\u70B9\u306E\u72B6\u614B\u3067\u3059\u3002"
  }
};
var ORDER2 = ["changed", "failed", "checking", "verified", "unchecked", "recorded", "suspect", "exception"];
function words(node) {
  const lang = node?.closest?.("[lang]")?.getAttribute("lang") || document.documentElement.lang || navigator.language || "en";
  return MESSAGES2[lang.toLowerCase().startsWith("ja") ? "ja" : "en"];
}
var concerningThePaper = (status) => status.claims.filter((claim) => claim.concerns_paper !== false);
var short = (hash) => typeof hash === "string" ? hash.slice(0, 8) : "?";
function bannerHost(rootEl) {
  let banner = rootEl.querySelector("#live-paper-live-status");
  if (!banner) {
    banner = document.createElement("div");
    banner.id = "live-paper-live-status";
    banner.className = "lp-live-status";
    banner.setAttribute("role", "status");
    banner.setAttribute("aria-live", "polite");
    const pane = rootEl.querySelector(".lp-manuscript-pane") || rootEl;
    pane.insertBefore(banner, pane.firstChild);
  }
  return banner;
}
function intactLine(rootEl) {
  let line = rootEl.querySelector("#live-paper-live-checked");
  if (!line) {
    line = document.createElement("p");
    line.id = "live-paper-live-checked";
    line.className = "lp-live-status lp-live-checked";
    line.setAttribute("role", "status");
    const panel = rootEl.querySelector("#lp-all-claims-panel");
    if (panel) panel.insertBefore(line, panel.firstChild);
    else bannerHost(rootEl).after(line);
  }
  return line;
}
function sayUnanswered(rootEl, since) {
  let line = rootEl.querySelector("#live-paper-live-unanswered");
  if (!line) {
    line = document.createElement("p");
    line.id = "live-paper-live-unanswered";
    line.className = "lp-live-status lp-live-unanswered";
    line.setAttribute("role", "status");
    const panel = rootEl.querySelector("#lp-all-claims-panel");
    if (panel) panel.insertBefore(line, panel.firstChild);
    else bannerHost(rootEl).after(line);
  }
  line.textContent = words(rootEl).unanswered(since && localClock(since, rootEl));
}
function claimButton(claim, text2) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lp-live-status-claim";
  button.dataset.claimId = claim.claim_id;
  button.textContent = text2;
  button.addEventListener("click", () => button.dispatchEvent(new CustomEvent(
    "live-paper:claim",
    { bubbles: true, detail: { id: claim.claim_id, navigate: true } }
  )));
  return button;
}
var fileName = (path) => String(path ?? "?").split("/").pop();
function changedSection(status, t2) {
  const concerned = concerningThePaper(status);
  const changed = concerned.filter((claim) => claim.present?.state === "changed");
  const differ = concerned.filter((claim) => claim.present?.state !== "changed" && claim.status === "value_mismatch");
  const section = document.createElement("div");
  section.className = "lp-live-status-broken";
  const list = (claims, say) => {
    const box = document.createElement("ul");
    for (const claim of claims) {
      const item = document.createElement("li");
      item.dataset.status = claim.present?.state ?? claim.status;
      item.append(claimButton(claim, say(claim)));
      box.append(item);
    }
    return box;
  };
  const lead = (text2) => Object.assign(document.createElement("strong"), { textContent: text2 });
  if (changed.length) {
    const filesOf = (claim) => [...new Set(claim.present.files.filter((file) => file.state === "changed").map((file) => fileName(file.path)))];
    const names = [...new Set(changed.flatMap(filesOf))];
    const shown = names.slice(0, 5).join(t2 === MESSAGES2.ja ? "\u3001" : ", ") + (names.length > 5 ? " \u2026" : "");
    const affected = document.createElement("p");
    affected.textContent = t2.affected(changed.length, concerned.length);
    section.append(lead(t2.changed(shown)), affected, list(changed, (claim) => {
      const values2 = claim.status === "value_mismatch" && claim.source_value != null ? ` (${t2.value(claim.stated_value, claim.source_value)})` : "";
      return `${claim.claim_id}: ${filesOf(claim).join(", ")}${values2}`;
    }));
  }
  if (differ.length) {
    section.append(lead(t2.mismatches(differ.length)), list(differ, (claim) => `${claim.claim_id}: ${t2.value_mismatch}` + (claim.source_value != null ? ` (${t2.value(claim.stated_value, claim.source_value)})` : "")));
  }
  return section;
}
function updateSection(status, t2, rebuildUrl) {
  const changed = concerningThePaper(status).filter((c) => c.update);
  const sources = /* @__PURE__ */ new Map();
  for (const claim of changed) {
    const entry = sources.get(claim.update.source) ?? { update: claim.update, claims: [] };
    entry.claims.push(claim.claim_id);
    sources.set(claim.update.source, entry);
  }
  const section = document.createElement("div");
  section.className = "lp-live-status-update";
  const lead = document.createElement("strong");
  lead.textContent = t2.update([...sources.values()].filter((s) => s.update.state === "changed").length);
  section.append(lead);
  const list = document.createElement("ul");
  for (const [source, { update, claims }] of sources) {
    const item = document.createElement("li");
    item.dataset.state = update.state;
    const detail = update.state === "missing" ? t2.removed : update.current_value != null ? t2.value(update.cited_value, update.current_value) : t2.hash(short(update.cited_hash), short(update.current_hash));
    item.textContent = `${source}: ${detail} \u2014 ${claims.join(", ")}`;
    list.append(item);
  }
  section.append(list);
  if (rebuildUrl && changed.some((c) => c.update.state === "changed")) {
    section.append(rebuildButton(rebuildUrl, changed, t2));
  }
  return section;
}
var requested = /* @__PURE__ */ new Set();
function rebuildButton(url, changed, t2) {
  const wrap = document.createElement("div");
  wrap.className = "lp-live-status-rebuild";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "stx-button";
  button.textContent = t2.rebuild;
  const note2 = document.createElement("span");
  const key = JSON.stringify(changed.map((c) => [c.claim_id, c.update.current_hash]));
  if (requested.has(key)) {
    button.disabled = true;
    note2.textContent = t2.requested;
  }
  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = t2.rebuilding;
    const csrf = document.querySelector('meta[name="live-paper-csrf-token"]')?.content;
    try {
      const response = await fetch(url, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", ...csrf ? { "X-CSRFToken": csrf } : {} },
        body: JSON.stringify({
          claim_ids: changed.map((c) => c.claim_id),
          sources: [...new Set(changed.map((c) => c.update.source))]
        })
      });
      note2.textContent = response.ok ? t2.requested : t2.failed;
      if (response.ok) requested.add(key);
      else button.disabled = false;
    } catch {
      note2.textContent = t2.failed;
      button.disabled = false;
    }
    button.textContent = t2.rebuild;
  });
  wrap.append(button, note2);
  return wrap;
}
function sayStates(rootEl, status, t2) {
  const line = intactLine(rootEl);
  const counted2 = status.claims.filter((claim) => claim.in_text !== false);
  const groups = /* @__PURE__ */ new Map();
  for (const claim of counted2) {
    const group = presentGroup(claim);
    groups.set(group, [...groups.get(group) ?? [], claim]);
  }
  const count = (group) => groups.get(group)?.length ?? 0;
  const neutral = count("recorded") + count("unchecked");
  line.dataset.checked = count("checking") ? "checking" : count("verified") === counted2.length ? "value" : neutral === counted2.length ? "unavailable" : "partly";
  line.hidden = !counted2.length;
  const time = localClock(status.checked_at, rootEl);
  if (line.dataset.checked === "value") {
    line.textContent = t2.all(counted2.length, time);
    return;
  }
  const detail = {
    recorded: groups.get("recorded")?.map((claim) => claim.present.as_of).filter(Boolean).sort().at(-1),
    unchecked: [...new Set((groups.get("unchecked") ?? []).map((claim) => t2.why[claim.present.reason]).filter(Boolean))].slice(0, 2).join(t2 === MESSAGES2.ja ? "\u3001" : ", ")
  };
  const said = ORDER2.filter(count).map((group) => t2.parts[group](count(group), detail[group]));
  const held = (groups.get("recorded") ?? []).filter((claim) => claim.present.held_in).length;
  if (held) said.push(t2.held(held));
  const kept = counted2.filter((claim) => claim.present?.not_published).length;
  if (kept) said.push(t2.notPublished(kept));
  line.textContent = t2.line(said, time);
  const open = [...groups.get("recorded") ?? [], ...groups.get("unchecked") ?? []].filter((claim) => !claim.present?.not_published);
  if (!open.length) return;
  const hint = document.createElement("small");
  hint.textContent = authorHint(rootEl);
  line.append(" ", hint);
}
function renderLiveStatus(rootEl, status) {
  const t2 = words(rootEl);
  const banner = bannerHost(rootEl);
  const broken = status.chain === "broken";
  const updates = concerningThePaper(status).some((c) => c.update);
  banner.dataset.state = broken ? "broken" : updates ? "update" : "intact";
  const parts = [];
  if (broken) parts.push(changedSection(status, t2));
  if (updates) parts.push(updateSection(status, t2, status.rebuild_url));
  banner.replaceChildren(...parts);
  banner.hidden = parts.length === 0;
  sayStates(rootEl, status, t2);
  intactLine(rootEl).dataset.state = banner.dataset.state;
  rootEl._livePaperLiveStatus = status;
}
function withLevel(url, level) {
  const target = new URL(url, location.href);
  target.searchParams.set("level", String(level));
  return target.origin === location.origin ? target.pathname + target.search : target.href;
}
async function refreshLiveReport(url) {
  try {
    const response = await fetch(url, {
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" }
    });
    if (!response.ok) console.warn("[live-paper] live report refresh failed", response.status);
  } catch (error) {
    console.warn("[live-paper] live report refresh failed", error);
  }
}
function bindLiveStatus(rootEl, apiBase, { triggers, levels, nothingToCheck = false } = {}) {
  const chosen = parseTriggers(triggers);
  if (nothingToCheck) chosen.button = false;
  chosen.levels = Array.isArray(levels) && levels.length ? levels : [1, 2];
  let level = Math.max(...chosen.levels.filter((n) => n <= 2), 1);
  let digest = null;
  let settled = null;
  let answeredAt = null;
  let stopped = false;
  let inFlight = null;
  let liveUrl = null;
  async function fetchStatus(more = "") {
    try {
      const response = await fetch(
        withBundleContext(`${apiBase}live-status?level=${level}${more}`),
        { headers: { Accept: "application/json" }, cache: "no-store" }
      );
      if (response.status === 404) {
        stop();
        unanswered();
        return null;
      }
      return response.ok ? await response.json() : null;
    } catch (error) {
      console.warn("[live-paper] live status check got no answer", error);
      return null;
    }
  }
  function unanswered() {
    rootEl.dispatchEvent(new CustomEvent("live-paper:live-status", { detail: null }));
  }
  function show2(status) {
    answeredAt = status.checked_at;
    rootEl.querySelector("#live-paper-live-unanswered")?.remove();
    if (!status.pending) markChecked(rootEl, status.checked_at);
    if (status.digest !== digest) {
      digest = status.digest;
      renderLiveStatus(rootEl, status);
      rootEl.dispatchEvent(new CustomEvent("live-paper:live-status", { detail: status }));
    }
    if (status.pending || status.digest === settled) return;
    if (settled !== null) rootEl.dispatchEvent(new CustomEvent("live-paper:evidence-updated"));
    settled = status.digest;
  }
  async function untilRead(status) {
    for (let wait = 700; status?.pending && !stopped; wait = Math.min(5e3, wait * 1.5)) {
      show2(status);
      await new Promise((resolve) => setTimeout(resolve, wait));
      if (stopped) return null;
      status = await fetchStatus(status.since ? `&since=${status.since}` : "");
    }
    return status;
  }
  async function check(options = {}) {
    if (stopped) return null;
    if (Number.isInteger(options.level) && chosen.levels.includes(options.level)) level = options.level;
    if (inFlight) return inFlight;
    inFlight = (async () => {
      try {
        if (liveUrl) await refreshLiveReport(withLevel(liveUrl, level));
        let status = await fetchStatus(options.force ? "&full=1" : "");
        if (status && status.live_url && status.live_url !== liveUrl) {
          liveUrl = status.live_url;
          await refreshLiveReport(withLevel(liveUrl, level));
          status = await fetchStatus();
        }
        status = await untilRead(status);
        if (!status) {
          unanswered();
          if (!stopped && !nothingToCheck) sayUnanswered(rootEl, answeredAt);
          return null;
        }
        show2(status);
        return status;
      } catch (error) {
        console.warn("[live-paper] live status check failed", error);
        return null;
      } finally {
        inFlight = null;
      }
    })();
    return inFlight;
  }
  const unbind = bindTriggers(rootEl, check, chosen);
  function stop() {
    stopped = true;
    unbind();
  }
  rootEl._livePaperStopLiveStatus = stop;
  rootEl._livePaperCheckLiveStatus = check;
  if (chosen.open) return check();
  unanswered();
  return Promise.resolve(null);
}

// src/scitex_live_paper/_django/static/live_paper/js/source-version.js
function link(href, text2) {
  const a = document.createElement("a");
  a.href = href;
  a.textContent = text2;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
function withoutNumbers(version, node) {
  const none = t("No number is connected to data yet.", {}, node);
  if (!version.short) return none;
  const at = localMoment2(version.committed_at);
  const built = at ? "This article was built from the {day} version of the project (commit {short}, {time})" : "This article was built from commit {short}";
  const later = version.dirty ? " and later changes that are not committed." : ".";
  const sentence = t(built + later, { short: version.short, day: at?.day, time: at?.stamp }, node);
  return sentence + (readerLanguage(node) === "ja" ? "" : " ") + none;
}
function renderSourceVersion(rootEl, version, numbers = null) {
  rootEl.querySelector("#live-paper-source-version")?.remove();
  if (!version) return null;
  const lang = readerLanguage(rootEl);
  const sentence = numbers === 0 ? withoutNumbers(version, rootEl) : inLocalTime(version.summary?.[lang] ?? version.summary?.en ?? (version.short ? t("This article was built from the sources at commit {short}", { short: version.short }, rootEl) : ""), version.committed_at);
  if (!sentence) return null;
  const line = document.createElement("p");
  line.id = "live-paper-source-version";
  line.className = "lp-source-version";
  line.dataset.dirty = version.dirty ? "true" : "false";
  line.append(sentence);
  const links = [];
  if (version.commit_url) links.push(link(version.commit_url, t("Commit", {}, rootEl)));
  if (version.history_url) links.push(link(version.history_url, t("History", {}, rootEl)));
  for (const a of links) line.append(" ", a);
  const status = rootEl.querySelector(".live-paper-status");
  const anchor = status?.querySelector("#live-paper-bundle-header");
  if (anchor) anchor.after(line);
  else (status ?? rootEl).prepend(line);
  return line;
}

// src/scitex_live_paper/_django/static/live_paper/js/viewer.js
var pdfjsUrl = new URL("../pdfjs/pdf.min.mjs", import.meta.url).href;
var pdfjsWorkerUrl = new URL(
  "../pdfjs/pdf.worker.min.mjs",
  import.meta.url
).href;
var root = document.getElementById("live-paper-root");
if (!root) {
  console.error("[live-paper] root element missing");
} else {
  boot(root);
}
async function boot(rootEl) {
  bindMenus(rootEl.ownerDocument);
  localizeStatic(rootEl.ownerDocument);
  showLocalDays(rootEl.ownerDocument);
  if (rootEl.dataset.scopedZoomUrl) {
    try {
      const { bindScopedZoom: bindScopedZoom2 } = await import(rootEl.dataset.scopedZoomUrl);
      useSharedScopedZoom(bindScopedZoom2);
    } catch (error) {
      console.warn("[live-paper] shared scoped zoom is unavailable", error);
    }
  }
  const apiBase = normalizeBase(rootEl.getAttribute("data-api-base") || "/api/");
  movePickerIntoHeaderSlot(rootEl);
  const emptyReason = rootEl.getAttribute("data-empty-reason") || "";
  if (emptyReason) {
    hideLoading(rootEl);
    renderEmptyState(rootEl, emptyReason);
    return;
  }
  bindReaderLayout(rootEl);
  bindClaimsPane(rootEl);
  bindPdfTheme(rootEl);
  bindPortEvents(rootEl, apiBase);
  const eventLog = createEventLog();
  bindEventLog(rootEl, eventLog);
  rootEl._livePaperEventLog = eventLog;
  preloadPdf(withBundleContext(apiBase + "pdf?doc_type=manuscript"));
  const workerPort = startPdfWorker();
  const factoryUrl = rootEl.dataset.pdfFactory;
  const modules = Promise.all([
    factoryUrl ? import(factoryUrl) : Promise.reject(new Error("SDK PDF factory URL missing")),
    import(pdfjsUrl)
  ]);
  modules.catch(() => {
  });
  const pingRequest = fetchJson(apiBase + "ping");
  const dashboardRequest = fetchOrNull(apiBase + "dashboard");
  pingRequest.catch(() => {
  });
  dashboardRequest.catch(() => {
  });
  let pdfjs;
  let createPdfViewer;
  try {
    let factory;
    [factory, pdfjs] = await modules;
    ({ createPdfViewer } = factory);
    pdfjs.GlobalWorkerOptions.workerSrc = pdfjsWorkerUrl;
    if (workerPort && !pdfjs.GlobalWorkerOptions.workerPort) pdfjs.GlobalWorkerOptions.workerPort = workerPort;
  } catch (err) {
    console.error("[live-paper] PDF.js failed to load", err);
    renderError("PDF.js bundle not available at " + pdfjsUrl);
    return;
  }
  let bundleInfo = null;
  let claimsPayload = null;
  try {
    const ping = await pingRequest;
    if (!ping || ping.ok !== true) {
      throw new Error("ping returned non-ok: " + JSON.stringify(ping));
    }
    const dash = await dashboardRequest;
    if (dash && dash.bundle && dash.claims) {
      bundleInfo = dash.bundle;
      claimsPayload = dash.claims;
    } else {
      bundleInfo = await fetchJson(apiBase + "bundle-info");
      claimsPayload = await fetchJson(apiBase + "claims");
    }
    setStatus(bundleInfo);
    applyClaimLegend(rootEl, claimsPayload?.legend);
    const key = rootEl.querySelector(".lp-claim-legend");
    if (key) localizeStatic(key);
    rootEl.dataset.paperStage = bundleInfo.paper_state?.stage_stated ? bundleInfo.paper_state.stage : "";
    renderReReviewBadge(rootEl, bundleInfo);
    renderSourceVersion(rootEl, bundleInfo.source_version, numbersInText(claimsPayload));
    rootEl._livePaperBundle = bundleInfo;
  } catch (err) {
    console.error("[live-paper] boot RPCs failed", err);
    if (isMissingPaper(String(err && err.message || err))) {
      hideLoading(rootEl);
      renderEmptyState(rootEl, String(err && err.message || err));
    } else {
      setStatus({ error: String(err) });
    }
  }
  const { packet, failure: packetFailure } = bundleInfo ? await loadReviewPacket(apiBase) : { packet: null, failure: null };
  startPresent(claimsPayload?.claims);
  let shownPacket = [packet, packetFailure];
  const showSummary = () => renderTraceSummary(rootEl, apiBase, shownPacket[0], claimsPayload, shownPacket[1]);
  showSummary();
  const evidence = createClaimEvidence(claimsInText(claimsPayload?.claims), packet);
  const gone = (claimsPayload?.claims ?? []).filter(isGone);
  if (claimsPayload) claimsPayload.claims = [...evidence.ordered, ...gone];
  const links = bindClaimDeepLinks([...evidence.reading, ...gone.map((claim) => claim.claim_id)], (id) => {
    navigateToClaim(id);
    showEvidenceDrawer(rootEl);
  });
  let sidebarOptions;
  if (claimsPayload) {
    try {
      sidebarOptions = renderClaimsSidebar(rootEl, claimsPayload, apiBase, evidence.index);
    } catch (err) {
      console.warn("[live-paper] claims sidebar render failed", err);
    }
  }
  function shownDetail() {
    return rootEl.querySelector("#lp-selection-panel:not([hidden]) .lp-claim-detail")?.dataset.claimId;
  }
  let paintMarks = null;
  rootEl.addEventListener("live-paper:live-status", (event) => {
    const claims = claimsPayload?.claims ?? [];
    const open = shownDetail();
    const before = JSON.stringify(claims.find((claim2) => claim2.claim_id === open)?.present);
    applyPresent(claims, event.detail);
    const claim = claims.find((entry) => entry.claim_id === open);
    if (claim && (event.detail || JSON.stringify(claim.present) !== before)) showClaim(ensureClaimsSidebar(rootEl), claim, true);
    showSummary();
    rootEl.querySelector("#lp-all-claims-panel")?.dispatchEvent(new CustomEvent("live-paper:claims-changed"));
    paintMarks?.();
  });
  if (bundleInfo) {
    void bindLiveStatus(rootEl, apiBase, {
      triggers: bundleInfo.live_check_triggers,
      levels: bundleInfo.live_check_levels,
      nothingToCheck: numbersInText(claimsPayload) === 0
    });
  }
  rootEl.addEventListener("live-paper:evidence-updated", async () => {
    invalidateEvidenceGraphs();
    rootEl.querySelector("#lp-format-panel-html iframe[src]")?.contentWindow?.location.reload();
    const { packet: next, failure: failure2 } = await loadReviewPacket(apiBase);
    if (next) evidence.update(next);
    const open = claimsPayload?.claims?.find((claim) => claim.claim_id === shownDetail());
    if (open) showClaim(ensureClaimsSidebar(rootEl), open, true);
    else closeClaimDetail(ensureClaimsSidebar(rootEl));
    if (next || failure2) {
      shownPacket = [next, failure2];
      showSummary();
    }
  });
  function navigateToClaim(id) {
    rootEl.dispatchEvent(new CustomEvent("live-paper:claim", { detail: { id, navigate: true } }));
  }
  const documents = bundleInfo?.documents ?? claimsPayload?.documents ?? [];
  const hasSupplement = documents.some((doc) => (doc?.doc_type ?? doc) === "supplementary");
  function showClaimInText(claim, { opened }) {
    const inHtml = showInHtml(claim.claim_id);
    if (inHtml || inHtml === false && opened) return;
    const overlay = toOverlay(claim, claimDocument(claim, viewer.docType));
    if (!overlay) return;
    showPdf();
    void viewer.goToClaim(overlay);
  }
  function showClaim(sidebar, claim, refresh) {
    renderClaimDetail(sidebar, claim, apiBase, {
      refresh,
      // With a supplement the pane says which document the claim is in.
      documents: hasSupplement,
      evidence: {
        entry: evidence.index.get(claim.claim_id),
        readingOrder: evidence.reading,
        inspectionOrder: evidence.inspection,
        navigate: navigateToClaim
      }
    });
  }
  rootEl.addEventListener("live-paper:selection-tab", (event) => {
    const sidebar = event.target;
    const id = sidebar.querySelector(".lp-claim-detail")?.dataset.claimId;
    const claim = claimsPayload?.claims?.find((entry) => entry.claim_id === id);
    if (claim) showClaim(sidebar, claim, true);
  });
  rootEl.addEventListener("live-paper:claim", (event) => {
    const id = event && event.detail ? event.detail.id : null;
    const claims = claimsPayload && Array.isArray(claimsPayload.claims) ? claimsPayload.claims : [];
    const claim = claims.find((c) => c && c.claim_id === id);
    if (!claim) return;
    try {
      const sidebar = ensureClaimsSidebar(rootEl);
      if (event.detail?.preview && (sidebar.dataset.pinnedClaim || !sidebar.querySelector("#lp-comments-panel").hidden)) return;
      if (!event.detail?.preview) {
        sidebar.removeAttribute("data-document-focused");
        sidebar.dataset.pinnedClaim = id;
        links.record(id);
      }
      if (event.detail?.navigate && !event.detail?.preview && sidebar.querySelector(".lp-claim-detail")?.dataset.claimId === id) {
        showClaimInText(claim, { opened: true });
        return;
      }
      showClaim(sidebar, claim, !event.detail?.preview);
      if (event.detail?.navigate && !event.detail?.preview) showClaimInText(claim, { opened: false });
    } catch (err) {
      console.warn("[live-paper] anchor detail render failed", err);
    }
  });
  const citationMeanings = claimsPayload?.citations?.meanings ?? {};
  const citationMarks = { ...claimsPayload?.citation_verification ?? {} };
  for (const item of claimsPayload?.citations?.items ?? []) {
    citationMarks[item.cite_key] = {
      ...citationMarks[item.cite_key] ?? {},
      status: item.status,
      citation_claim: item
    };
  }
  rootEl.addEventListener("live-paper:citation", (event) => {
    const key = event?.detail?.key;
    if (!key || !Object.hasOwn(citationMarks, key)) return;
    renderCitationDetail(ensureClaimsSidebar(rootEl), key, citationMarks[key], apiBase, null, citationMeanings);
  });
  const pdfContainer = ensurePdfContainer(rootEl);
  const navigation2 = rootEl.querySelector("#live-paper-navigation");
  const { showPdf, showInHtml } = bindManuscriptFormats(rootEl, navigation2);
  const viewer = new PDFViewer({
    ...sidebarOptions,
    showPdf,
    evidencePane: true,
    citationVerification: citationMarks,
    citationMeanings,
    onCitationSelect(key, citation, goToReference) {
      const sidebar = ensureClaimsSidebar(rootEl);
      showEvidenceDrawer(rootEl);
      renderCitationDetail(sidebar, key, citation, apiBase, goToReference, citationMeanings);
    },
    navigation: {
      container: navigation2,
      // A narrow reader (phone) has no room for a page rail beside the
      // paper: start it minimized; the reader opens it from its toggle.
      initiallyOpen: !isNarrowReader(rootEl)
    },
    container: pdfContainer,
    pdfjs,
    createPdfViewer,
    workerSrc: pdfjsWorkerUrl,
    apiBase
  });
  if (claimsPayload && Array.isArray(claimsPayload.claims)) {
    paintMarks = () => viewer.setClaims(claimsInText(claimsPayload.claims));
    paintMarks();
  }
  bindDocumentSwitch(rootEl, pdfContainer, viewer, documents);
  try {
    viewer.setComments(await fetchComments(apiBase));
  } catch (err) {
    console.warn("[live-paper] comments boot fetch failed", err);
  }
  let commentTarget;
  function openComments(sidebar, { page, note: note2, focus }) {
    const panel = sidebar.querySelector("#lp-comments-panel");
    const ready = showComments(panel, {
      apiBase,
      page,
      note: note2,
      document: viewer.docType,
      claimId: sidebar.querySelector("#lp-selection-panel .lp-claim-detail")?.dataset.claimId,
      onComments: (comments) => viewer.setComments(comments)
    });
    if (focus) void ready.then(() => {
      if (!panel.hidden) panel.querySelector("textarea")?.focus();
    });
  }
  rootEl.addEventListener("live-paper:comments-tab", (event) => {
    openComments(event.target, commentTarget ?? { page: viewer.currentPage() });
  });
  const download = rootEl.querySelector("#live-paper-download-pdf");
  if (bundleInfo && download) {
    download.href = withBundleContext(apiBase + "pdf?download=1");
    bindPdfDownloads(rootEl, viewer.claims, download.href);
  }
  const single = rootEl.querySelector("[data-single-file-download]");
  if (bundleInfo && single) {
    single.href = withBundleContext(
      new URL("../single-file.html", new URL(apiBase, location.href)).href
    );
    if (numbersInText(claimsPayload) === 0) {
      single.title = t("This reader with the PDF (and its supplement), as one HTML file that opens offline");
      single.querySelector(".lp-download-label").textContent = t("HTML view (offline, one file)");
    }
    single.hidden = false;
  }
  const zip = rootEl.querySelector("[data-bundle-download]");
  const holdsEvidence = !claimsPayload || claimsInText(claimsPayload.claims).some((claim) => claim.source_file || claim.source_session || evidence.index.has(claim.claim_id));
  if (bundleInfo && zip && holdsEvidence) {
    zip.href = withBundleContext(new URL("../bundle.zip", new URL(apiBase, location.href)).href);
    zip.hidden = false;
  }
  for (const link2 of [single, zip]) {
    link2?.addEventListener("click", () => {
      const menu = link2.closest("details");
      if (menu) menu.open = false;
    });
  }
  if (bundleInfo && download) bindDownloadSizes(rootEl, withBundleContext(apiBase + "download-sizes"));
  const menuUrl = rootEl.dataset.pdfContextMenu;
  if (menuUrl) {
    import(menuUrl).then(({ ContextMenu }) => {
      viewer.stopContextMenu = bindPdfContextMenu2(ContextMenu, viewer, {
        revealSidebar: () => showEvidenceDrawer(rootEl),
        commentOnPage(page, note2) {
          const sidebar = ensureClaimsSidebar(rootEl);
          showEvidenceDrawer(rootEl);
          const tab = sidebar.querySelector("#lp-comments-tab");
          if (tab.getAttribute("aria-selected") === "true") {
            openComments(sidebar, { page, note: note2, focus: true });
          } else {
            commentTarget = { page, note: note2, focus: true };
            tab.click();
            commentTarget = null;
          }
          tab.focus({ preventScroll: true });
        }
      });
    }).catch((error) => console.warn("[live-paper] PDF actions unavailable", error));
  }
  if (await viewer.showDocument("manuscript")) {
    viewer.fullScreen = bindPdfEnlarge(rootEl, viewer);
    bindOpenInNewWindow(rootEl, viewer);
    bindFullScreenButton(rootEl, viewer);
    bindScrollImmersive(rootEl, () => isNarrowReader(rootEl));
    bindClaimSupports(rootEl, viewer, apiBase);
    void showClaimCoverage(apiBase, viewer, rootEl.querySelector("#live-paper-coverage"), {
      // On a phone the pane covers the paper: close it so the mark shows.
      locate(target) {
        if (isNarrowReader(rootEl)) hideEvidenceDrawer(rootEl);
        void viewer.goTo(target);
      }
    });
  }
  const shareStatus = bindShare(rootEl);
  openSharedClaim(rootEl, viewer.claims, shareStatus, (id) => {
    const claim = viewer.claims.find((entry) => entry.claim_id === id);
    if (claim) showClaimInText(claim, { opened: false });
  });
  if (new URL(location.href).searchParams.get("shared") !== "1") links.openFromHash();
}
function preloadPdf(href) {
  const link2 = document.createElement("link");
  link2.rel = "preload";
  link2.as = "fetch";
  link2.crossOrigin = "anonymous";
  link2.href = href;
  document.head.append(link2);
}
function startPdfWorker() {
  try {
    return new Worker(pdfjsWorkerUrl, { type: "module" });
  } catch {
    return null;
  }
}
window.LivePaperPDFViewer = PDFViewer;
