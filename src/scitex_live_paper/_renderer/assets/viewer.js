/* scitex-live-paper / M1 viewer
 *
 * Loads the bundled PDF via PDF.js, paints an overlay rectangle per
 * claim anchor (page + bbox from `claims.json[claim].anchor`), and
 * dispatches `live-paper:claim` CustomEvents when a region is clicked
 * (consumed by the claims sidebar — issue M1-3 — and by this page's own
 * claim panel, #lp-viewer-claim-panel).
 *
 * No CDN: pdf.min.mjs / pdf.worker.min.mjs are vendored beside this
 * file. Paths are passed in as data-* attributes on #live-paper-pdf-host.
 */

/* Claim-status → overlay class. Vocabulary owned by the claim registry
 * that wrote claims.json (palette v1.3). registered / not_found fall through to
 * the default grey overlay. Legacy "partial" is normalized to
 * "suspect" at bundle ingest, so it never reaches this map. */
const STATUS_CLASS = {
  verified: "lp-status-verified",
  suspect: "lp-status-suspect",
  mismatch: "lp-status-mismatch",
  missing: "lp-status-missing",
  // "unsourced" folds into the amber bucket, so it maps onto
  // the SUSPECT class rather than getting one of its own. Here the
  // class is purely a colour selector — the status word itself is
  // rendered verbatim by the sidebar, so folding the hue costs no
  // information. Without this entry classFor() returns '' and an
  // unsourced anchor draws unstyled.
  unsourced: "lp-status-suspect",
};

function classFor(status) {
  return STATUS_CLASS[(status || "").toLowerCase()] || "";
}

function emitClaimEvent(id) {
  // The event channel is documented in README ("MVP loop"); the claims
  // sidebar (M1-3) subscribes to it.
  window.dispatchEvent(new CustomEvent("live-paper:claim", { detail: { id } }));
}

/**
 * An empty page box sized to the page viewport, with its claim overlay.
 * The raster is painted later, only while the page is near the viewport.
 */
function pageSlot(page, pageNumber, scale) {
  const viewport = page.getViewport({ scale });
  const pageEl = document.createElement("div");
  pageEl.className = "lp-page";
  pageEl.dataset.page = String(pageNumber);
  pageEl.style.width = `${viewport.width}px`;
  pageEl.style.height = `${viewport.height}px`;
  const overlay = document.createElement("div");
  overlay.className = "lp-overlay";
  pageEl.appendChild(overlay);
  return { pageEl, overlay, viewport, page };
}

/**
 * Canvas backing scale: device pixels, at most 2x (a 3x phone page would
 * take 26 MB per canvas for no visible gain) and 16 M pixels.
 */
function backingScale(viewport, ratio = window.devicePixelRatio || 1) {
  const wanted = Math.min(Math.max(ratio, 1), 2);
  const limit = Math.sqrt(16777216 / (viewport.width * viewport.height));
  return Math.max(1, Math.min(wanted, limit));
}

/** Paint *slot*'s page into a fresh device-pixel canvas under its overlay. */
async function paintPage(slot) {
  const { page, viewport, pageEl } = slot;
  const ratio = backingScale(viewport);
  const canvas = document.createElement("canvas");
  canvas.width = Math.floor(viewport.width * ratio);
  canvas.height = Math.floor(viewport.height * ratio);
  canvas.style.width = `${viewport.width}px`;
  canvas.style.height = `${viewport.height}px`;
  slot.task = page.render({
    canvasContext: canvas.getContext("2d"),
    viewport,
    transform: ratio === 1 ? undefined : [ratio, 0, 0, ratio, 0, 0],
  });
  try {
    await slot.task.promise;
  } finally {
    slot.task = null;
  }
  pageEl.prepend(canvas);
  slot.canvas = canvas;
}

/** Drop *slot*'s raster (or its render in flight) to free its memory. */
function releasePage(slot) {
  slot.task?.cancel();
  slot.canvas?.remove();
  slot.canvas = null;
  try { slot.page.cleanup(); } catch { /* a render is still finishing */ }
}

/**
 * Paint pages only while they are within half a viewport of the visible
 * area, nearest first and one at a time, once a fling through the paper has
 * come to rest; release the ones that scroll away.
 */
function paintNearViewport(slots, signal) {
  const near = new Set();
  let busy = false;
  let lastScroll = -Infinity;
  window.addEventListener("scroll", () => { lastScroll = performance.now(); }, { passive: true, signal });
  async function scrollRest(quiet = 120) {
    for (let wait = quiet - (performance.now() - lastScroll); wait > 0;
      wait = quiet - (performance.now() - lastScroll)) {
      await new Promise((resolve) => setTimeout(resolve, wait));
    }
  }
  async function pump() {
    if (busy) return;
    busy = true;
    try {
      for (;;) {
        await scrollRest();
        const middle = window.innerHeight / 2;
        const next = [...near].filter((slot) => !slot.canvas).sort((a, b) => {
          const ra = a.pageEl.getBoundingClientRect();
          const rb = b.pageEl.getBoundingClientRect();
          return Math.abs((ra.top + ra.bottom) / 2 - middle) - Math.abs((rb.top + rb.bottom) / 2 - middle);
        })[0];
        if (!next) break;
        await paintPage(next).catch(() => {});
        if (!near.has(next)) releasePage(next);
      }
    } finally {
      busy = false;
    }
  }
  const bySlot = new Map(slots.map((slot) => [slot.pageEl, slot]));
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      const slot = bySlot.get(entry.target);
      if (entry.isIntersecting) near.add(slot);
      else if (near.delete(slot)) releasePage(slot);
    }
    void pump();
  }, { rootMargin: "50% 0px" });
  for (const slot of slots) observer.observe(slot.pageEl);
  return observer;
}

/**
 * Convert a PDF-space bbox `[x0, y0, x1, y1]` (origin bottom-left) to a
 * top-left CSS rect on the rendered canvas. Uses the viewport's
 * convertToViewportRectangle so the maths is correct under any zoom.
 */
function pdfBboxToCssRect(viewport, bbox) {
  const [vx0, vy0, vx1, vy1] = viewport.convertToViewportRectangle(bbox);
  const left = Math.min(vx0, vx1);
  const top = Math.min(vy0, vy1);
  const w = Math.abs(vx1 - vx0);
  const h = Math.abs(vy1 - vy0);
  return { left, top, w, h };
}

function paintAnchor(overlay, viewport, claim, doc = "manuscript") {
  const a = anchorIn(claim, doc);
  if (!a || !Array.isArray(a.bbox) || a.bbox.length !== 4) return;
  const rect = pdfBboxToCssRect(viewport, a.bbox);

  const el = document.createElement("button");
  el.type = "button";
  el.className = `lp-claim-anchor ${classFor(claim.status)}`;
  el.dataset.claimId = claim.claim_id;
  el.dataset.status = claim.status || "registered";
  el.style.left = `${rect.left}px`;
  el.style.top = `${rect.top}px`;
  el.style.width = `${rect.w}px`;
  el.style.height = `${rect.h}px`;
  el.title = readableValue(claim.claim_value) || claim.claim_id;
  el.setAttribute("aria-label", `Claim ${claim.claim_id}`);
  el.addEventListener("click", () => emitClaimEvent(claim.claim_id));
  overlay.appendChild(el);
}

/**
 * A claim value as the reader shows it: a figure claim states
 * `\ref{fig:<name>}`, shown as "Figure (<name>)" (the evidence panel, with the
 * manuscript text, names it "Figure N"); never raw TeX.
 */
function readableValue(value) {
  if (typeof value !== "string") return value;
  const ref = /^\s*\\(?:ref|autoref|cref|Cref)\s*\{\s*([^{}]+?)\s*\}\s*$/.exec(value);
  if (!ref) return value;
  const figure = /^(?:fig|figure)[:._-]/i.test(ref[1]);
  const words = ref[1].replace(/^(?:fig|figure)[:._-]/i, "").replace(/[_\-:.\s]+/g, " ").trim();
  if (!figure) return words || ref[1];
  return words ? `Figure (${words})` : "Figure";
}

/** One `<dt>/<dd>` row; the value is inserted as text, never HTML. */
function panelRow(dl, term, value) {
  if (value === null || value === undefined || value === "") return;
  const dt = document.createElement("dt");
  dt.textContent = term;
  const dd = document.createElement("dd");
  dd.textContent = typeof value === "string" ? value : JSON.stringify(value);
  dl.append(dt, dd);
}

/**
 * The claim panel beside the pages (#lp-viewer-claim-panel): opens on the
 * `live-paper:claim` event an anchor click dispatches, shows the claim as
 * claims.json records it, closes on its button or Esc. Returns a function
 * that hands the panel the loaded claims.
 */
function bindClaimPanel() {
  // With an evidence report: the shared evidence panel (viewer-evidence-panel.js).
  const evidence = window.LivePaperViewerEvidence?.bind() ?? null;
  if (evidence) return evidence;
  const panel = document.getElementById("lp-viewer-claim-panel");
  if (!panel) return () => {};
  const title = panel.querySelector(".lp-viewer-claim-panel-title");
  const body = panel.querySelector(".lp-viewer-claim-panel-body");
  let byId = new Map();

  function open(id) {
    const c = byId.get(id);
    if (!c) return;
    title.textContent = `Claim ${c.claim_id}`;
    body.textContent = "";
    const dl = document.createElement("dl");
    const meta = c.metadata || {};
    panelRow(dl, "Status", c.resolved_status || c.status || "registered");
    panelRow(dl, "Value", meta.value?.display ?? readableValue(c.claim_value));
    panelRow(dl, "Context", meta.context);
    panelRow(dl, "Printed in", placementText(c));
    panelRow(dl, "Source file", c.source_file);
    panelRow(dl, "Source session", c.source_session);
    panelRow(dl, "Source hash", c.source_hash);
    panelRow(dl, "Verified at", window.LivePaperLocalStamp?.(c.verified_at) ?? c.verified_at);
    body.append(dl);
    panel.dataset.claimId = c.claim_id;
    panel.dataset.status = (c.status || "registered").toLowerCase();
    panel.hidden = false;
    document.body.classList.add("lp-viewer-panel-open");
  }

  function close() {
    panel.hidden = true;
    document.body.classList.remove("lp-viewer-panel-open");
  }

  window.addEventListener("live-paper:claim", (ev) => open(ev?.detail?.id));
  panel.querySelector(".lp-viewer-claim-panel-close")?.addEventListener("click", close);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !panel.hidden) close();
  });
  return (claims) => {
    byId = new Map(claims.map((c) => [c?.claim_id, c]));
  };
}

/**
 * A claim's place in *document*: the manuscript's is `claim.anchor`, the
 * supplement's `claim.supplementary_anchor` (from the supplement's anchors
 * file), so a claim printed in both has a mark in each.
 */
function anchorIn(claim, doc = "manuscript") {
  return doc === "supplementary" ? claim?.supplementary_anchor : claim?.anchor;
}

/** Where a claim is printed: "Main text, page 3", "Supplementary, page 2", both, or null. */
function placementText(claim) {
  const places = [];
  if (Number.isInteger(claim?.anchor?.page)) places.push(`Main text, page ${claim.anchor.page}`);
  if (Number.isInteger(claim?.supplementary_anchor?.page)) {
    places.push(`Supplementary, page ${claim.supplementary_anchor.page}`);
  }
  return places.length ? places.join("; ") : null;
}

/** The first document a claim is printed in: the manuscript, else the supplement. */
function claimDocument(claim) {
  if (Number.isInteger(claim?.anchor?.page)) return "manuscript";
  if (Number.isInteger(claim?.supplementary_anchor?.page)) return "supplementary";
  return null;
}

function groupClaimsByPage(claims, doc = "manuscript") {
  const out = new Map();
  for (const c of claims) {
    const p = anchorIn(c, doc)?.page;
    if (!Number.isInteger(p)) continue;
    if (!out.has(p)) out.set(p, []);
    out.get(p).push(c);
  }
  return out;
}

async function loadClaims(url) {
  if (!url) return [];
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`claims fetch failed: ${resp.status}`);
  const data = await resp.json();
  // Accept either a bare list or the {claims: [...]} wrapper — same
  // shape the Python loader (scitex_live_paper.bundle) handles.
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.claims)) return data.claims;
  return [];
}

async function bootstrap() {
  const host = document.getElementById("live-paper-pdf-host");
  if (!host) return;
  const setPanelClaims = bindClaimPanel();

  const pdfUrl = host.dataset.pdfUrl;
  const claimsUrl = host.dataset.claimsUrl;
  const pdfjsUrl = host.dataset.pdfjsUrl;
  const workerUrl = host.dataset.pdfjsWorkerUrl;

  let pdfjsLib;
  try {
    pdfjsLib = await import(pdfjsUrl);
  } catch (err) {
    host.innerHTML = `<div class="lp-error">PDF.js failed to load: ${err.message}</div>`;
    return;
  }
  if (workerUrl) {
    pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;
  }

  // The bundle's PDFs: the manuscript and, when bundled, the supplement, each
  // with its own anchors map (claim_id -> place in that PDF).
  const documents = [
    { type: "manuscript", label: "Main", pdfUrl, anchorsUrl: host.dataset.anchorsUrl },
  ];
  if (host.dataset.supplementaryPdfUrl) {
    documents.push({
      type: "supplementary",
      label: "Supplementary",
      pdfUrl: host.dataset.supplementaryPdfUrl,
      anchorsUrl: host.dataset.supplementaryAnchorsUrl,
    });
  }

  let pdfDoc, claims;
  try {
    [pdfDoc, claims] = await Promise.all([
      pdfjsLib.getDocument(pdfUrl).promise,
      loadClaims(claimsUrl),
    ]);
  } catch (err) {
    host.innerHTML = `<div class="lp-error">Bundle load failed: ${err.message}</div>`;
    return;
  }

  // Anchors read from each PDF's anchors sidecar (see
  // scitex_live_paper._pdf_anchors). They were measured on those exact PDF
  // bytes: the manuscript's replace an inline claim.anchor for the same
  // claim, the supplement's are the claim's `supplementary_anchor`.
  for (const doc of documents) {
    const anchors = await loadAnchors(doc.anchorsUrl);
    const key = doc.type === "supplementary" ? "supplementary_anchor" : "anchor";
    claims = claims.map((c) =>
      anchors[c?.claim_id] ? { ...c, [key]: anchors[c.claim_id] } : c
    );
  }

  setPanelClaims(claims);
  const rail = document.getElementById("lp-viewer-nav");
  const pdfs = new Map([["manuscript", Promise.resolve(pdfDoc)]]);
  let shown = null;
  let painting = null;
  let switching = Promise.resolve();

  /** Lay out *type*'s pages and claim marks in the host. */
  async function showDocument(type) {
    if (shown === type) return;
    const doc = documents.find((d) => d.type === type);
    if (!doc) return;
    if (!pdfs.has(type)) pdfs.set(type, pdfjsLib.getDocument(doc.pdfUrl).promise);
    const pdf = await pdfs.get(type);
    const pages = await Promise.all(
      Array.from({ length: pdf.numPages }, (_, i) => pdf.getPage(i + 1))
    );
    const first = shown === null;
    painting?.abort();
    painting = new AbortController();
    // The pages & bookmarks rail takes its room before the page scale is set.
    if (first && rail && window.LivePaperViewerNav &&
        !window.matchMedia("(max-width: 760px)").matches) {
      document.body.classList.add("lp-viewer-nav-open");
    }
    // 125%, or narrower when the screen is: a phone gets the page at its width.
    const shell = host.parentElement;
    const style = getComputedStyle(shell);
    const room = shell.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const fit = room / pages[0].getViewport({ scale: 1 }).width;
    const scale = fit > 0 ? Math.min(1.25, fit) : 1.25;

    // Every page box (and its claim anchors) exists at once, so the scroll
    // height and anchors are right; rasters follow the reader (see above).
    const byPage = groupClaimsByPage(claims, type);
    const slots = pages.map((page, i) => pageSlot(page, i + 1, scale));
    for (const [i, slot] of slots.entries()) {
      for (const claim of byPage.get(i + 1) || []) {
        paintAnchor(slot.overlay, slot.viewport, claim, type);
      }
    }
    host.replaceChildren(...slots.map((slot) => slot.pageEl));
    host.dataset.document = type;
    shown = type;
    switcher?.select(type);
    window.LivePaperViewerNav?.build(rail, pdf, slots.map((slot) => slot.pageEl));
    const observer = paintNearViewport(slots, painting.signal);
    painting.signal.addEventListener("abort", () => {
      observer.disconnect();
      for (const slot of slots) releasePage(slot);
    });
    if (!first) window.scrollTo({ top: 0 });
  }

  /** Show *type* (queued, so quick switches never interleave). */
  function show(type) {
    switching = switching.then(() => showDocument(type)).catch((err) => {
      console.error("[live-paper] could not open the " + type + " PDF", err);
    });
    return switching;
  }

  const switcher = documents.length > 1 ? documentSwitcher(host, documents, show) : null;
  await show("manuscript");

  /** Open the document claim *id* is printed in, at its mark. */
  async function goToClaim(id) {
    const claim = claims.find((c) => c?.claim_id === id);
    const type = claimDocument(claim);
    if (!type) return false;
    if (shown !== type) await show(type);
    const mark = host.querySelector(`.lp-claim-anchor[data-claim-id="${CSS.escape(id)}"]`);
    mark?.scrollIntoView({ block: "center", behavior: "smooth" });
    return Boolean(mark);
  }
  window.LivePaperViewer = {
    show,
    goToClaim,
    documents: documents.map((d) => d.type),
    get shown() { return shown; },
  };
}

async function loadAnchors(url) {
  if (!url) return {};
  try {
    const resp = await fetch(url);
    return resp.ok ? await resp.json() : {};
  } catch {
    return {}; /* no overlays from the sidecar; the PDF still renders */
  }
}

/**
 * The Main / Supplementary switch above the pages (only when the bundle
 * carries a supplement). Returns `{select(type)}` to mark the shown document.
 */
function documentSwitcher(host, documents, show) {
  const bar = document.createElement("div");
  bar.className = "lp-document-switch";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Document");
  const buttons = new Map();
  for (const doc of documents) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.document = doc.type;
    button.textContent = doc.label;
    button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", () => show(doc.type));
    buttons.set(doc.type, button);
    bar.append(button);
  }
  host.before(bar);
  return {
    select(type) {
      for (const [key, button] of buttons) button.setAttribute("aria-pressed", String(key === type));
    },
  };
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", bootstrap);
} else {
  bootstrap();
}

export {
  anchorIn,
  backingScale,
  bootstrap,
  claimDocument,
  classFor,
  groupClaimsByPage,
  pdfBboxToCssRect,
  placementText,
};
