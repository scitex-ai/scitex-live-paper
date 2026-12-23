// Search inside the PDF (Ctrl+K anywhere in the reader; Ctrl+F in the paper).
//
// The browser's own Ctrl+F searches the page around the paper, not the
// paper: the PDF's text lives in pdf.js, page by page. This module reads each
// page's text once (pdf.js getTextContent), finds every match of the query
// across the text items of a page, highlights the matches on the rendered
// pages and walks through them: Enter / Shift+Enter (or the arrows) for the
// next / previous match, Esc to close. The count reads "3 / 17".
//
// Highlights are drawn in a layer over each page surface, in PDF coordinates
// converted by the surface (surface.pdfToViewportRect), so they follow zoom
// and are repainted when a page is rendered again. Text from the PDF is
// never inserted into the page; only the query the reader typed is shown.

import { t } from "./i18n.js";

/** Text of one page and where each of its text items sits. */
export function pageIndex(items) {
  let text = "";
  const parts = [];
  for (const item of items) {
    if (typeof item?.str !== "string" || !item.str) continue;
    if (text) text += " ";
    const [, , , d, x, y] = item.transform || [1, 0, 0, 1, 0, 0];
    const height = item.height || Math.abs(d) || 10;
    parts.push({ start: text.length, end: text.length + item.str.length,
      x, y, width: item.width || 0, height });
    text += item.str;
  }
  return { text: text.toLowerCase(), parts };
}

/** Every match of *query* on one indexed page: [{ rects: [[x0,y0,x1,y1]] }]. */
export function pageMatches(index, query) {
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
      rects.push([p.x + p.width * from, p.y - p.height * 0.25,
        p.x + p.width * to, p.y + p.height * 0.9]);
    }
    if (rects.length) found.push({ rects });
  }
  return found;
}

function el(tag, attrs = {}, text) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}

/**
 * The search box over the paper. *host* holds the box; *scope* is the paper
 * (Ctrl+F inside it opens the box); *goTo({page, bbox})* scrolls the reader.
 */
export function createPdfSearch({ host, scope, goTo }) {
  let pdf = null;
  let indexes = null;
  let matches = [];
  let current = -1;
  const surfaces = new Map();

  const box = el("div", { class: "lp-pdf-search", role: "search", hidden: "" });
  const input = el("input", { type: "search", "aria-label": t("Search in the PDF"),
    placeholder: t("Search in the PDF"), autocomplete: "off" });
  const count = el("span", { class: "lp-pdf-search-count", "aria-live": "polite" });
  const prev = el("button", { type: "button", "aria-label": t("Previous match"), title: t("Previous match") + " (Shift+Enter)" }, "↑");
  const next = el("button", { type: "button", "aria-label": t("Next match"), title: t("Next match") + " (Enter)" }, "↓");
  const close = el("button", { type: "button", "aria-label": t("Close search"), title: t("Close search") + " (Esc)" }, "×");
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
        Object.assign(mark.style, { left: `${Math.min(x0, x1)}px`, top: `${Math.min(y0, y1)}px`,
          width: `${Math.abs(x1 - x0)}px`, height: `${Math.abs(y1 - y0)}px` });
        layer.append(mark);
      }
    }
    surface.element.append(layer);
  }

  function paintAll() {
    for (const page of surfaces.keys()) paint(page);
  }

  function show(i) {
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
    if (!all || query !== input.value) return; // a newer query is on its way
    matches = all.flatMap((index, i) => pageMatches(index, query).map((m) => ({ ...m, page: i + 1 })));
    show(0);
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
      show(current + (event.shiftKey || event.key === "ArrowUp" ? -1 : 1));
    } else if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      hide();
    }
  });
  prev.addEventListener("click", () => show(current - 1));
  next.addEventListener("click", () => show(current + 1));
  close.addEventListener("click", hide);
  document.addEventListener("keydown", (event) => {
    if (typeof event.key !== "string" || !(event.ctrlKey || event.metaKey) || event.altKey) return;
    const key = event.key.toLowerCase();
    const inPaper = scope && event.target instanceof Node && scope.contains(event.target);
    if (key === "k" || (key === "f" && inPaper)) {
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
    },
  };
}
