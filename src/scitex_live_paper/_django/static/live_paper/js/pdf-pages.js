/**
 * Virtualized page list over the SDK page renderer.
 *
 * The SDK renderer (`createPdfViewer`) is the only raster / text / link
 * renderer; this list hands it one page at a time. Every page gets a slot
 * sized from its viewport, so the scroll height, the page rail and claim
 * navigation work at once. Three things keep scrolling smooth:
 *
 * - Nothing renders while the reader scrolls. Previews (small chunks) start
 *   once a scroll has rested for `REST_MS`; sharp pages (raster plus a text
 *   layer of hundreds of runs) and releases (removing those runs) wait until
 *   the reader has SETTLED for `SETTLE_MS`, so the pauses between flicks stay
 *   free. A page caught mid-render holds its next chunk until the scroll rests
 *   again (PDF.js `onContinue`).
 * - Every slot gets a PREVIEW: a raster of the page at a fraction of its CSS
 *   size, drawn once (nearest pages first, in the pauses between scrolls) and
 *   kept for the life of the document; a zoom only stretches it. A fling
 *   therefore shows the pages it passes (soft for a moment, then sharp)
 *   instead of empty boxes, at a few MB per paper.
 * - Sharp pages (an SDK renderer with its text and link layers) are mounted
 *   for the pages within `margin` viewports of the visible area and kept until
 *   they are `keep` viewports away, so reading back and forth re-renders
 *   nothing.
 *
 * Work order at rest: sharp visible pages, previews of the kept pages, sharp
 * neighbours, then the remaining previews.
 *
 * `createPagedPdfViewer(createPdfViewer)` returns a factory with the SDK
 * factory's signature and API, plus one extra hook: `onPageLayout(page,
 * viewport, surface)` reports every page's slot geometry as soon as it is laid
 * out; `onPageRender` still fires when a page's SDK layers are on screen.
 * `onDarkPage(page)` tells of a page that is dark in the file itself.
 */

import { isDarkPage } from "./page-tone.js";

/** Preview raster size as a fraction of the slot's CSS size, and its cap. */
export const PREVIEW_RATIO = 0.75;
const PREVIEW_MAX_PIXELS = 600_000;
/** A scroll counts as rested after this long without a scroll event... */
const REST_MS = 120;
/** ...and the reader as settled (no flick coming) after this long. */
const SETTLE_MS = 300;

export function createPagedPdfViewer(createPdfViewer, { margin = 1, keep = 1.5 } = {}) {
  if (typeof createPdfViewer !== "function") throw new TypeError("SDK PDF factory required");
  return (options) => new PagedPdfViewer(createPdfViewer, options, margin, keep);
}

class PagedPdfViewer {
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
    this.live = new Map();
    this.retired = new Set();
    this.zones = { visible: new Set(), near: new Set(), kept: new Set() };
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
    const pages = epoch === this.epoch && !this.destroyed
      ? await Promise.all(Array.from({ length: doc.numPages }, (_, index) => doc.getPage(index + 1)))
      : null;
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
    const width = this.container.clientWidth
      - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0);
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
      const element = document.createElement("div");
      element.className = "lp-pdf-page-slot";
      element.dataset.page = String(index + 1);
      Object.assign(element.style, { position: "relative", margin: "0 auto" });
      const render = document.createElement("div");
      render.className = "lp-pdf-page-render";
      element.append(render);
      fragment.append(element);
      return { element, render, preview: null };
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
        viewportToPdfPoint: (x, y) => viewport.convertToPdfPoint(x, y),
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
    (scroller ?? window).addEventListener("scroll", () => { this.lastScroll = performance.now(); },
      { passive: true, signal: this.listeners.signal });
    // Seed the zones from the layout now: the observers report a frame later,
    // and the first page must not wait for them.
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
          // Released once the reader settles, not in the middle of a fling.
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
      for (;;) {
        await this.scrollRest(REST_MS);
        const job = epoch === this.epoch && !this.destroyed ? this.nextJob() : null;
        if (!job) break;
        if (job.heavy && performance.now() - this.lastScroll < SETTLE_MS) {
          await this.scrollRest(SETTLE_MS);
          continue; // the reader may have moved on: choose again
        }
        await job.run();
      }
    })().finally(() => { this.running = null; });
    return this.running;
  }

  async scrollRest(quiet) {
    for (let wait = quiet - (performance.now() - this.lastScroll); wait > 0;
      wait = quiet - (performance.now() - this.lastScroll)) {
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
    return sharpen(choose(visible, blurred))
      || (retiring && { heavy: true, run: () => this.release(retiring) })
      || preview(choose(kept, bare))
      || sharpen(choose(near, blurred))
      || preview(choose(every, bare))
      || null;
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
      slot.element.dataset.paper = "dark"; // css/reader-pages.css: shown as it is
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
      viewport: proxy.getViewport({ scale: this.scale * ratio }),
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
        src: undefined,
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
          onMarksChange: undefined,
          // The slot already reported this page's layout (sizeSlots). The
          // one-page renderer numbers its page 1, so passing the hook on
          // would file page N's surface as page 1 (a jump to a mark on page 1
          // then scrolled to the last page rendered).
          onPageLayout: undefined,
        },
      });
      // A link to another page scrolls the whole list, not the one-page view.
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
    try { this.pages[page - 1]?.cleanup(); } catch { /* still rendering elsewhere */ }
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
      destroy: async () => {},
    };
    return { ...this.runtime, getDocument: () => ({ promise: Promise.resolve(view) }) };
  }

  getScale() { return this.scale; }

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

  getMarks() { return this.marks.map((mark) => ({ ...mark })); }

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
}

function scrollParent(element) {
  for (let node = element.parentElement; node; node = node.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(node).overflowY)) return node;
  }
  return null;
}
