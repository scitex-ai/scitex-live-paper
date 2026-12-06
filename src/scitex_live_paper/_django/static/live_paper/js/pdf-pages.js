/**
 * Virtualized page list over the SDK page renderer.
 *
 * The SDK renderer (`createPdfViewer`) renders EVERY page of the document it
 * loads, one after another, and renders them all again on each zoom or fit,
 * emptying its container while it does. On a 16-page paper that is seconds of
 * main-thread work on a laptop and about a minute on a phone, and each refit
 * throws the reader back to page 1.
 *
 * This keeps the SDK as the only raster / text / link renderer but hands it
 * one page at a time. Every page gets a slot sized from its viewport, so the
 * scroll height, the page rail and claim navigation work at once. A page is
 * mounted — an SDK renderer over a one-page view of the loaded document — only
 * while its slot is within `margin` viewports of the visible area, nearest
 * first and one at a time, and it is released when it leaves. A zoom resizes
 * the slots in place (the scroll position stays) and re-renders only the
 * mounted pages.
 *
 * `createPagedPdfViewer(createPdfViewer)` returns a factory with the SDK
 * factory's signature and API, plus one extra hook: `onPageLayout(page,
 * viewport, surface)` reports every page's slot geometry as soon as it is laid
 * out; `onPageRender` still fires when a page's SDK layers are on screen.
 */
export function createPagedPdfViewer(createPdfViewer, { margin = 0.5 } = {}) {
  if (typeof createPdfViewer !== "function") throw new TypeError("SDK PDF factory required");
  return (options) => new PagedPdfViewer(createPdfViewer, options, margin);
}

class PagedPdfViewer {
  constructor(factory, options, margin) {
    this.factory = factory;
    this.options = options;
    this.container = options.container;
    this.hooks = options.hooks ?? {};
    this.runtime = options.pdfjs;
    this.scale = options.scale ?? null;
    this.margin = margin;
    this.interactive = true;
    this.tool = options.tool;
    this.marks = [];
    this.epoch = 0;
    this.doc = null;
    this.pages = [];
    this.slots = [];
    this.live = new Map();
    this.near = new Set();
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

  /** Page scale at which the first page fills the container's content width. */
  fitScale() {
    const page = this.pages[0];
    if (!page) return null;
    const style = getComputedStyle(this.container);
    const width = this.container.clientWidth
      - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0);
    const scale = width / page.getViewport({ scale: 1 }).width;
    return width > 0 && Number.isFinite(scale) ? scale : null;
  }

  layout() {
    const fragment = document.createDocumentFragment();
    this.slots = this.pages.map((_page, index) => {
      const element = document.createElement("div");
      element.className = "lp-pdf-page-slot";
      element.dataset.page = String(index + 1);
      Object.assign(element.style, { position: "relative", margin: "0 auto" });
      fragment.append(element);
      return { element };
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

  observe() {
    this.observer?.disconnect();
    this.near.clear();
    const scroller = scrollParent(this.container);
    this.listeners?.abort();
    this.listeners = new AbortController();
    (scroller ?? window).addEventListener("scroll", () => { this.lastScroll = performance.now(); },
      { passive: true, signal: this.listeners.signal });
    this.observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        const page = Number(entry.target.dataset.page);
        if (entry.isIntersecting) this.near.add(page);
        else this.near.delete(page);
      }
      for (const page of [...this.live.keys()]) {
        if (!this.near.has(page)) this.release(page);
      }
      void this.pump();
    }, { root: scroller, rootMargin: `${this.margin * 100}% 0px` });
    for (const slot of this.slots) this.observer.observe(slot.element);
  }

  /**
   * Render pages near the viewport, nearest first, one at a time. While the
   * reader is flinging through the paper, wait for the scroll to rest: the
   * pages flown past are never rendered, and the scroll keeps the main thread.
   */
  pump() {
    if (this.running) return this.running;
    const epoch = this.epoch;
    this.running = (async () => {
      for (;;) {
        await this.scrollRest();
        const page = this.nextPage();
        if (!page || epoch !== this.epoch || this.destroyed) break;
        await this.mount(page);
      }
    })().finally(() => { this.running = null; });
    return this.running;
  }

  async scrollRest(quiet = 120) {
    for (let wait = quiet - (performance.now() - this.lastScroll); wait > 0;
      wait = quiet - (performance.now() - this.lastScroll)) {
      await new Promise((resolve) => setTimeout(resolve, wait));
    }
  }

  nextPage() {
    const pending = [...this.near].filter((page) => this.live.get(page)?.scale !== this.scale);
    if (pending.length < 2) return pending[0];
    const scroller = scrollParent(this.container);
    const bounds = scroller ? scroller.getBoundingClientRect() : { top: 0, bottom: innerHeight };
    const middle = (bounds.top + bounds.bottom) / 2;
    const distance = (page) => {
      const rect = this.slots[page - 1].element.getBoundingClientRect();
      return Math.abs((rect.top + rect.bottom) / 2 - middle);
    };
    return pending.sort((a, b) => distance(a) - distance(b))[0];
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
        container: this.slots[page - 1].element,
        pdfjs: this.pageRuntime(page),
        scale,
        hooks: {
          ...this.hooks,
          onPageRender: (_one, viewport, surface) => this.hooks.onPageRender?.(page, viewport, surface),
          onPenInput: (input) => this.hooks.onPenInput?.({ ...input, page }),
          onRegionSelect: (region) => this.hooks.onRegionSelect?.({ ...region, page }),
          onMarksChange: undefined,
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
   * awaited, so a jump the reader makes meanwhile is never undone.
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
    this.observer?.disconnect();
    this.observer = null;
    this.listeners?.abort();
    for (const page of [...this.live.keys()]) this.release(page);
    this.near.clear();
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
