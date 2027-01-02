/** Native bundle adapter for LivePaper's public rich PDF provider.
 * This is the only place the PDF component knows the native bundle/API DTOs.
 */
import { createPdfNavigation, createRichPdfViewer } from "./pdf-provider.js";
import { createPagedPdfViewer } from "./pdf-pages.js";
import { createPdfSearch } from "./pdf-search.js";
import { withBundleContext } from "./_utils.js";
import { bindEvidencePane } from "./pdf-evidence-pane.js";
import { commentIn, toComment, toOverlay, toOverlays } from "./pdf-marks.js";
import { bindPressAreas } from "./press-areas.js";
import { createBibliographyHighlights } from "./bibliography-highlights.js";
import { paintClaimCoverage } from "./claim-coverage.js";
import { postComment } from "./comments.js";
import { renderEvidencePreview, renderNumberSource } from "./claim-details.js";
import { claimKind } from "./claim-summary.js";
import { citationSourceElement } from "./citation-source.js";
import { bindScopedZoom } from "../../../../_renderer/assets/graph-controls.js";
import { isNarrowReader } from "./reader-layout.js";
import { t } from "./i18n.js";
import { followWords } from "./shared-words.js";

export { BAR_GAP_PT, barBox, markMeaning, toComment, toOverlay, toOverlays } from "./pdf-marks.js";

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
    followWords(options.navigation?.container);
    this.container.classList.add("pdf-viewer-host");
    this.releasePressAreas = bindPressAreas(this.container, PAGE);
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
          // The page list's own picture of it, too.
          onDarkPage: (page) => {
            const picture = options.navigation?.container
              ?.querySelector(`.rpdf-nav-pages canvas[data-page="${page}"]`);
            if (picture) picture.dataset.paper = "dark";
          },
          onPageRender: (page, _viewport, surface) => {
            bibliography.pageRendered(page, surface);
            search.pageRendered(page, surface);
            paintClaimCoverage(surface, this.coverageByPage.get(this.docType + ":" + page));
          },
        },
        textLayer: true, linkLayer: true },
      ports: {
        documents: { resolve: (docType) => ({ id: String(docType || "manuscript"),
          // A stable URL: the server's content ETag keeps the PDF cacheable.
          src: withBundleContext(this.apiBase + "pdf?doc_type=" + encodeURIComponent(docType || "manuscript")) }) },
        // Each document shows the claims printed in it (main text / supplement).
        overlays: { list: (document) => this.claims.flatMap((claim) => toOverlays(claim, document?.id)) },
        feed: options.feedContainer && {
          list: (document) => this.claims.map((claim) => ({
            id: claim.claim_id,
            label: claim.claim_id,
            overlayId: toOverlay(claim, document?.id)?.id,
            data: claim,
          })),
          renderEntry: (entry) => options.renderFeedEntry(entry.data),
          navigate: (overlay) => {
            options.showPdf?.();
            this.navigation.goTo(overlay);
          },
        },
        comments: {
          list: (document) => this.comments.filter((c) => commentIn(c, document?.id)).map(toComment),
          create: async (document, target, body) => {
            const nativeTarget = target.overlayId ? { claim_id: target.overlayId } : { page: target.page, bbox: target.bbox,
              ...(document?.id && document.id !== "manuscript" ? { document: document.id } : {}) };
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
    // Always through the switch queue: a jump made while another document is
    // still loading would be measured on the outgoing pages.
    if (!(await this.showDocument(overlay.document ?? "manuscript"))) return;
    // A number printed in several places was perhaps pressed in a later one:
    // while one of its marks is on view, the page stays.
    const stays = this.isOnView(overlay.id);
    this.provider.selectOverlay(overlay.id);
    if (!stays) this.navigation.goTo(overlay);
  }
  /** Whether a mark of claim *id* is wholly on view in the reader. */
  isOnView(id) {
    const view = (this.container.closest(".lp-reader-document") || this.container).getBoundingClientRect();
    return [...this.container.querySelectorAll(".lp-rich-overlay")].some((mark) => {
      const box = mark.getBoundingClientRect();
      return mark.dataset.overlayId === id && box.height > 0 && box.top >= Math.max(view.top, 0) &&
        box.bottom <= Math.min(view.bottom, window.innerHeight);
    });
  }
  /** Bring *target* ({document?, page, bbox?}) into view, in its document. */
  async goTo(target) {
    if (!(await this.showDocument(target.document ?? "manuscript"))) return;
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
          bubbles: true, detail: { document: docType },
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
    ], ...(this.docType && this.docType !== "manuscript" ? { document: this.docType } : {}) };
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
  renderPlaceholder(message = t("No PDF available.")) {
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
    this.releasePressAreas();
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
