/** Native bundle adapter for LivePaper's public rich PDF provider.
 * This is the only place the PDF component knows the native bundle/API DTOs.
 */
import { createPdfNavigation, createRichPdfViewer } from "./pdf-provider.js";
import { createPagedPdfViewer } from "./pdf-pages.js";
import { createPdfSearch } from "./pdf-search.js";
import { withBundleContext } from "./_utils.js";
import { pickAnchor } from "./claim-overlays.js";
import { claimText } from "./claim-order.js";
import { claimGroup, markMeaning } from "./claim-summary.js";
import { createBibliographyHighlights } from "./bibliography-highlights.js";
import { paintClaimCoverage } from "./claim-coverage.js";
import { postComment } from "./comments.js";
import { renderEvidencePreview } from "./claim-details.js";
import { bindScopedZoom } from "../../../../_renderer/assets/graph-controls.js";
import { isNarrowReader } from "./reader-layout.js";

export function toOverlay(claim) {
  const anchor = pickAnchor(claim);
  if (!Number.isInteger(anchor?.page) || anchor.page < 1 ||
      !Array.isArray(anchor.bbox) || anchor.bbox.length !== 4 || !anchor.bbox.every(Number.isFinite)) return null;
  const figure = claim.claim_type === "figure" || claim.figure_id || claim.extras?.figure_id;
  // The group the registry resolved wins (a verified claim whose chain has a
  // hand-declared step is an exception), as in the claim summary's counts.
  const group = claimGroup(claim);
  return { id: claim.claim_id, page: anchor.page, bbox: figure ? barBox(anchor) : anchor.bbox,
    appearance: figure ? "region" : "highlight",
    label: "Trace evidence for " + (claimText(claim) ?? claim.claim_id) + " (" + group + ")",
    status: group === markMeaning(claim.status) ? claim.status : group,
    readonly: claim.readonly === true || claim.extras?.locked === true,
    target: { figureId: claim.figure_id ?? claim.extras?.figure_id ?? null } };
}
/**
 * One overlay for every place the claim is printed: its anchor, then each of
 * the anchors file's `occurrences` (a value printed in the text and again in a
 * table). All carry the claim's id, so they open, select and colour as one.
 */
export function toOverlays(claim) {
  const first = toOverlay(claim);
  if (!first) return [];
  const anchor = pickAnchor(claim);
  const figure = first.appearance === "region";
  const seen = new Set([first.page + ":" + first.bbox.join(",")]);
  const overlays = [first];
  for (const place of Array.isArray(anchor.occurrences) ? anchor.occurrences : []) {
    if (!Number.isInteger(place?.page) || place.page < 1 || !Array.isArray(place.bbox) ||
        place.bbox.length !== 4 || !place.bbox.every(Number.isFinite)) continue;
    const bbox = figure ? barBox({ ...anchor, bbox: place.bbox }) : place.bbox;
    const key = place.page + ":" + bbox.join(",");
    if (seen.has(key)) continue;
    seen.add(key);
    overlays.push({ ...first, page: place.page, bbox });
  }
  return overlays;
}
/** A figure claim is marked by a bar on its left, drawn on the left edge of
 * its overlay (claim-marks.css, pdf-export.js). The overlay therefore starts
 * at the bar: at the anchors' `bar_x`, where the writer's PDF draws its own
 * bar just left of the text column, else a little left of the figure. The
 * rest of the box is the figure's, so the figure stays the hit area. */
export const BAR_GAP_PT = 4;
export function barBox(anchor) {
  const [x0, y0, x1, y1] = anchor.bbox;
  const bar = Number.isFinite(anchor.bar_x) ? Math.min(anchor.bar_x, x0) : x0 - BAR_GAP_PT;
  return [bar, y0, x1, y1];
}
export { markMeaning };
export function toComment(comment) {
  const { claim_id, ...region } = comment.target || {};
  return { id: comment.id, body: comment.body, author: comment.author,
    target: claim_id ? { overlayId: claim_id } : region };
}

/** One element per page, rendered or not (see pdf-pages.js). */
export const PAGE = ".lp-pdf-page-slot";

export class PDFViewer {
  constructor(options) {
    this.container = options.container;
    this.apiBase = options.apiBase;
    this.claims = [];
    this.coverageByPage = new Map();
    this.comments = [];
    this.pageSurfaces = new Map();
    const bibliography = createBibliographyHighlights(options.citationVerification, options.onCitationSelect);
    // Search inside the paper (Ctrl+K; Ctrl+F in the paper): pdf-search.js.
    const paper = this.container.closest(".lp-reader-document") || this.container;
    const searchAnchor = document.createElement("div");
    searchAnchor.className = "lp-pdf-search-anchor";
    paper.prepend(searchAnchor);
    const search = createPdfSearch({
      host: searchAnchor,
      scope: paper,
      goTo: (target) => this.navigation.goTo(target),
    });
    this.search = search;
    this.navigation = createPdfNavigation({
      ...options.navigation,
      pdfjs: options.pdfjs,
      onDocument: (doc) => {
        bibliography.documentLoaded(doc);
        search.documentLoaded(doc);
      },
    });
    this.container.classList.add("pdf-viewer-host");
    this.provider = createRichPdfViewer({
      container: this.container,
      feedContainer: options.feedContainer,
      // The SDK renders pages; the paged list hands it only the pages near
      // the viewport, so a long paper opens and scrolls at the cost of ~3 pages.
      createPdfViewer: createPagedPdfViewer(options.createPdfViewer),
      rendererOptions: { pdfjs: this.navigation.runtime, workerSrc: options.workerSrc,
        // Fit page (the default) means a whole page at once: the reader
        // never scrolls inside a page to read it (Ctrl + 0 returns here);
        // fit width (W) fills the pane's width instead.
        fitHeight: () => (this.fitMode === "width" ? null : pageHeight(this.container)),
        hooks: {
          // Every page's slot exists from the start: the rail, claim jumps and
          // notes reach a page before it is rendered.
          onPageLayout: (page, viewport, surface) => {
            this.pageSurfaces.set(page, { viewport, surface });
            this.navigation.pageRendered(page, surface);
          },
          onPageRender: (page, _viewport, surface) => {
            bibliography.pageRendered(page, surface);
            search.pageRendered(page, surface);
            if (this.docType === "manuscript") {
              paintClaimCoverage(surface, this.coverageByPage.get(page));
            }
          },
        },
        textLayer: true, linkLayer: true },
      ports: {
        documents: { resolve: (docType) => ({ id: String(docType || "manuscript"),
          // A stable URL: the server's content ETag keeps the PDF cacheable.
          src: withBundleContext(this.apiBase + "pdf?doc_type=" + encodeURIComponent(docType || "manuscript")) }) },
        overlays: { list: () => this.claims.flatMap(toOverlays) },
        feed: options.feedContainer && {
          list: () => this.claims.map((claim) => ({
            id: claim.claim_id,
            label: claim.claim_id,
            overlayId: toOverlay(claim)?.id,
            data: claim,
          })),
          renderEntry: (entry) => options.renderFeedEntry(entry.data),
          navigate: (overlay) => {
            options.showPdf?.();
            this.navigation.goTo(overlay);
          },
        },
        comments: {
          list: () => this.comments.map(toComment),
          create: async (_document, target, body) => {
            const nativeTarget = target.overlayId ? { claim_id: target.overlayId } : { page: target.page, bbox: target.bbox };
            const comment = await postComment(this.apiBase, { body, target: nativeTarget });
            this.comments.push(comment);
            return toComment(comment);
          },
        },
        preview: options.inlineEvidence && { render: (panel, overlay, signal) => {
          const claim = this.claims.find((claim) => claim.claim_id === overlay.id);
          if (claim) renderEvidencePreview(panel, claim, this.apiBase, signal);
        } },
        events: { emit: (event) => {
          const fromFeed = event.type === "feed-select";
          const fromOverlay = !options.inlineEvidence && event.overlay
            && (event.type === "overlay-select" || event.type === "overlay-preview");
          if (fromFeed || fromOverlay) {
            this.container.dispatchEvent(new CustomEvent("live-paper:claim", {
              bubbles: true,
              detail: {
                id: fromFeed ? event.entry.id : event.overlay.id,
                preview: event.type === "overlay-preview",
              },
            }));
          }
          if (fromOverlay && event.type === "overlay-select" && event.overlay.target?.figureId) {
            this.container.dispatchEvent(new CustomEvent("live-paper:evidence-request", {
              bubbles: true, detail: { port: "figure", target: event.overlay.target.figureId },
            }));
          }
          this.container.dispatchEvent(new CustomEvent("live-paper:pdf", { bubbles: true, detail: event }));
        } },
      },
    });
    this.zoomListeners = new AbortController();
    const { signal } = this.zoomListeners;
    const manuscript = this.container.closest(".lp-reader-document") || this.container;
    bindScopedZoom(manuscript, (action, point) => this.zoomAt(action, point), signal);
    const navigation = options.navigation.container;
    bindScopedZoom(navigation, (action) => zoomNavigation(navigation, action), signal);
    options.bindClaimFilters?.(this.provider.setFeedFilter);
    this.provider.renderer.setInteractive(false);
    if (options.evidencePane) this.stopEvidencePane = bindEvidencePane(this.container);
  }
  goToClaim(overlay) {
    this.provider.selectOverlay(overlay.id);
    this.navigation.goTo(overlay);
  }
  setClaims(claims) { this.claims = claims || []; this.provider.setOverlays(this.claims.flatMap(toOverlays)); }
  setCoverage(findings) {
    this.coverageByPage.clear();
    for (const finding of findings) {
      const page = this.coverageByPage.get(finding.page) || [];
      page.push(finding);
      this.coverageByPage.set(finding.page, page);
    }
    if (this.docType !== "manuscript") return;
    for (const [page, { surface }] of this.pageSurfaces) {
      paintClaimCoverage(surface, this.coverageByPage.get(page));
    }
  }
  setComments(comments) { this.comments = comments || []; this.provider.setComments(this.comments.map(toComment)); }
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
      this.renderPlaceholder("No PDF available.");
      return false;
    }
  }

  /** Refit (a whole page) when the reader's width or height changes. */
  watchFitWidth() {
    this.resizeObserver?.disconnect();
    const scroller = readerScroller(this.container);
    // Refit when the width changes or something appears above the pages (the
    // coverage line arrives after the first fit). Not when only the height
    // changes: a phone's claim sheet would shrink the page to a stamp.
    const above = () => this.container.getBoundingClientRect().top
      - (scroller instanceof Element ? scroller.getBoundingClientRect().top - scroller.scrollTop : 0);
    // ...and when the height a page may take changes (a host's dock or
    // stylesheet arriving late). On a phone that height is null (fit width),
    // so its claim sheet opening below the paper changes nothing.
    const size = () => [this.container.clientWidth,
      Math.round(above()) * 100_000 + Math.round(pageHeight(this.container) ?? 0)];
    let [width, height] = size();
    this.resizeObserver = new ResizeObserver(() => {
      const [nextWidth, nextHeight] = size();
      if (nextWidth <= 0 || (Math.abs(nextWidth - width) < 2 && Math.abs(nextHeight - height) < 2)) return;
      [width, height] = [nextWidth, nextHeight];
      clearTimeout(this.resizeTimer);
      if (this.manualZoom === undefined) {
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
      Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1]),
    ] };
  }

  currentPage() {
    const viewport = readerScroller(this.container).getBoundingClientRect();
    const pages = [...this.container.querySelectorAll(PAGE)];
    const visible = pages.findIndex((page) => page.getBoundingClientRect().bottom > viewport.top);
    return visible >= 0 ? visible + 1 : (pages.length ? 1 : null);
  }

  zoomAt(action, point) {
    if (!this.loaded) return false;
    clearTimeout(this.resizeTimer);
    if (action === "reset" || action === "fit-width") {
      // Ctrl + 0: fit page; W: fit width. Either is kept as the pane resizes.
      this.fitMode = action === "fit-width" ? "width" : "page";
      this.manualZoom = undefined;
    } else {
      const current = this.manualZoom ?? this.provider.renderer.getScale();
      const factor = action === "in" ? 1.2 : 1 / 1.2;
      // Include the fit-width scale when it already falls outside the usual range.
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
    const pages = [...this.container.querySelectorAll(PAGE)];
    const index = pages.findIndex((page) => page.getBoundingClientRect().bottom > y);
    const before = pages[index]?.getBoundingClientRect();
    const fractionY = before && Math.max(0, Math.min(1, (y - before.top) / before.height));
    const fractionX = before && point && point.x >= before.left && point.x <= before.right
      ? (point.x - before.left) / before.width : null;
    const restore = () => {
      const after = this.container.querySelectorAll(PAGE)[index]?.getBoundingClientRect();
      if (!before || !after) return;
      scroller.scrollBy({
        top: after.top - before.top + fractionY * (after.height - before.height),
        left: fractionX === null ? 0 : after.left + fractionX * after.width - point.x,
        behavior: "instant",
      });
    };
    const target = scale ?? renderer.fitScale?.();
    if (typeof renderer.resize === "function" && target) {
      // Correct against the synchronous resize, BEFORE awaiting the render:
      // a rail click, claim jump or scroll made while the pages render then
      // stands. Correcting after the await threw the reader back to the page
      // measured before it (review of #172).
      renderer.resize(target);
      restore();
      await renderer.setScale(target);
      return;
    }
    await (scale === null ? renderer.fitWidth() : renderer.setScale(scale));
    restore();
  }

  clear() { this.container.replaceChildren(); }
  renderPlaceholder(message = "No PDF available.") {
    this.clear(); const placeholder = document.createElement("p");
    placeholder.className = "pdf-placeholder"; placeholder.textContent = message; this.container.append(placeholder);
  }
  render() { return this.provider.renderer.setScale(this.provider.renderer.getScale()); }
  setZoom(delta) { return this.provider.renderer.setScale(Math.max(0.4, Math.min(3, this.provider.renderer.getScale() + delta))); }
  setFitWidth() { return this.provider.renderer.fitWidth(); }
  get zoomPercent() { return Math.round(this.provider.renderer.getScale() * 100); }
  destroy() {
    clearTimeout(this.resizeTimer);
    this.resizeObserver?.disconnect();
    this.zoomListeners.abort();
    this.pageSurfaces.clear();
    this.stopEvidencePane?.();
    this.stopContextMenu?.();
    this.navigation.destroy();
    this.provider.destroy();
  }
}

function readerScroller(container) {
  for (let node = container.parentElement; node; node = node.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(node).overflowY)) return node;
  }
  return container.ownerDocument.scrollingElement;
}

/** The height a page may take so it is seen whole: the reader's scroll box
 * without its padding and whatever sits above the pages (the coverage line). */
function pageHeight(container) {
  // A phone fits the width: in portrait that already shows a whole page, and
  // the claim sheet below the paper would otherwise shrink it to a stamp.
  const root = container.closest("#live-paper-root");
  if (root && isNarrowReader(root)) return null;
  // So does a phone turned sideways: wide enough for the desktop layout, but a
  // whole page in its short pane would be a stamp (a desktop keeps the page).
  const view = container.ownerDocument.defaultView;
  if (view?.matchMedia?.("(pointer: coarse)").matches && view.innerHeight < 500) return null;
  const scroller = readerScroller(container);
  if (!(scroller instanceof Element) || scroller === container.ownerDocument.scrollingElement) return null;
  const style = getComputedStyle(scroller);
  const top = parseFloat(style.paddingTop) || 0;
  const bottom = parseFloat(style.paddingBottom) || 0;
  const above = container.getBoundingClientRect().top - scroller.getBoundingClientRect().top
    + scroller.scrollTop - top;
  // A small gap below the page, so its bottom edge is seen to end.
  const height = scroller.clientHeight - top - bottom - Math.max(0, above) - 8;
  return height > 0 ? height : null;
}

function zoomNavigation(container, action) {
  if (container.hasAttribute("data-collapsed")) return false;
  const list = container.querySelector(".rpdf-nav-content > :not([hidden]) > :is(.rpdf-nav-pages, .rpdf-nav-bookmarks)");
  if (!list) return false;
  const zoom = Number(list.style.zoom || 1);
  list.style.zoom = String(action === "reset" ? 1 :
    Math.max(0.5, Math.min(3, zoom + (action === "in" ? 0.2 : -0.2))));
}

/** Use the viewer's existing overlay buttons as entry points to the side pane. */
function bindEvidencePane(container) {
  const listeners = new AbortController();
  const { signal } = listeners;
  let lastScroll = -Infinity;
  let hover;
  function select(anchor, preview) {
    if (!preview) {
      for (const current of container.querySelectorAll('.lp-rich-overlay[aria-current="true"]')) {
        current.removeAttribute("aria-current");
      }
      anchor.setAttribute("aria-current", "true");
    }
    container.dispatchEvent(new CustomEvent("live-paper:claim", {
      bubbles: true,
      detail: { id: anchor.dataset.overlayId, preview },
    }));
  }
  container.ownerDocument.addEventListener("scroll", (event) => {
    if (!event.target.contains?.(container)) return;
    lastScroll = performance.now();
    clearTimeout(hover);
  }, { capture: true, passive: true, signal });
  container.addEventListener("pointerenter", (event) => {
    const anchor = event.target;
    if (!anchor.matches?.(".lp-rich-overlay") || container.closest("[data-pdf-pan]")) return;
    event.stopImmediatePropagation();
    if (event.pointerType === "touch" || performance.now() - lastScroll < 120) return;
    clearTimeout(hover);
    hover = setTimeout(() => {
      if (anchor.isConnected) select(anchor, true);
    }, 160);
  }, { capture: true, signal });
  container.addEventListener("pointerleave", (event) => {
    if (event.target.matches?.(".lp-rich-overlay")) clearTimeout(hover);
  }, { capture: true, signal });
  container.addEventListener("focus", (event) => {
    if (event.target.matches?.(".lp-rich-overlay")) event.stopImmediatePropagation();
  }, { capture: true, signal });
  container.addEventListener("click", (event) => {
    const anchor = event.target.closest?.(".lp-rich-overlay");
    if (!anchor) return;
    event.stopImmediatePropagation();
    clearTimeout(hover);
    select(anchor, false);
  }, { capture: true, signal });
  return () => {
    clearTimeout(hover);
    listeners.abort();
  };
}
