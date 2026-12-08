const zoomScopes = new WeakMap();
let sdkBinding;

export function useSharedScopedZoom(binding) {
  sdkBinding = binding;
}
const zoomKeys = { __proto__: null, "+": "in", "=": "in", "-": "out", "0": "reset" };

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

/** Zoom the SVG inside its own scrollable viewport. Native scrolling also
 * supports arrow keys, trackpads and touch without changing the PDF zoom. */
export function graphControls(viewport, signal) {
  const controls = document.createElement("div");
  controls.className = "lp-graph-controls";
  controls.setAttribute("role", "group");
  controls.setAttribute("aria-label", "Evidence graph controls");
  viewport.tabIndex = 0;
  viewport.setAttribute("role", "region");
  viewport.setAttribute("aria-label", "Evidence graph viewport");

  let zoom = 1;
  const step = 0.25;
  const minimum = 0.5;
  const maximum = 4;

  function button(label, text, action) {
    const control = document.createElement("button");
    control.type = "button";
    control.className = "stx-button";
    control.setAttribute("aria-label", label);
    control.title = label;
    control.textContent = text;
    control.addEventListener("click", action);
    return control;
  }

  const out = button("Zoom out of evidence graph", "−", () => resize(zoom - step));
  const inside = button("Zoom in on evidence graph", "+", () => resize(zoom + step));
  const reset = button("Reset evidence graph zoom", "Reset zoom", () => resize(1, true));
  const percent = document.createElement("output");
  controls.append(out, inside, reset, percent, downloadMenu(viewport));

  function updatePan() {
    viewport.toggleAttribute("data-can-pan",
      viewport.scrollWidth > viewport.clientWidth || viewport.scrollHeight > viewport.clientHeight);
  }

  function resize(next, resetPosition = false, point) {
    const previous = zoom;
    zoom = Math.max(minimum, Math.min(maximum, next));
    const bounds = point && viewport.getBoundingClientRect();
    const centerX = bounds ? point.x - bounds.left : viewport.clientWidth / 2;
    const centerY = bounds ? point.y - bounds.top : viewport.clientHeight / 2;
    const x = (viewport.scrollLeft + centerX) * zoom / previous - centerX;
    const y = (viewport.scrollTop + centerY) * zoom / previous - centerY;
    viewport.style.setProperty("--lp-graph-zoom", String(zoom));
    viewport.scrollTo({
      left: resetPosition ? 0 : x,
      top: resetPosition ? 0 : y,
      behavior: "instant",
    });
    out.disabled = zoom <= minimum;
    inside.disabled = zoom >= maximum;
    percent.textContent = Math.round(zoom * 100) + "%";
    updatePan();
  }
  function shortcut(action, point) {
    if (action === "reset") resize(1, true);
    else resize(zoom + (action === "in" ? step : -step), false, point);
  }
  bindScopedZoom(viewport, shortcut, signal);
  bindScopedZoom(controls, (action) => shortcut(action), signal);
  resize(1);

  const observer = new ResizeObserver(updatePan);
  observer.observe(viewport);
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
  return controls;
}

function downloadMenu(viewport) {
  const menu = document.createElement("details");
  const title = document.createElement("summary");
  title.textContent = "Download graph";
  const status = document.createElement("span");
  status.setAttribute("role", "status");
  menu.append(title);
  for (const format of ["svg", "png"]) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "stx-button";
    button.textContent = format.toUpperCase();
    button.addEventListener("click", async () => {
      button.disabled = true;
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
        menu.open = false;
        title.focus({ preventScroll: true });
      } catch {
        status.textContent = "Graph download failed. Try again.";
      } finally {
        button.disabled = false;
      }
    });
    menu.append(button);
  }
  menu.append(status);
  return menu;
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
