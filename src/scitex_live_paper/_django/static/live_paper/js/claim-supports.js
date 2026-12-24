/**
 * Spines from a sentence claim to the claims it rests on.
 *
 * A sentence (a conclusion, say) is registered with the claims it rests on;
 * contract 1.6.0 carries them in its graph, and `api/claim-supports` lists
 * each sentence's direct supports with their own states. Hovering the
 * sentence (tapping it on a phone, where selecting it keeps them) draws a line
 * from it to each support on view, and lights the support in its state's
 * colour; a support on a page out of view is a "p. N" marker at the edge of
 * the paper that jumps there. Citations and files have no mark on the page:
 * a hint names them, and what fails, while a mouse is over the sentence. A
 * selected sentence and a tap get no hint: the evidence pane says all of it.
 *
 * One fixed layer over the paper's pane, in viewport coordinates: nothing in
 * the page moves, and it is redrawn as the paper scrolls or resizes.
 */
import { withBundleContext } from "./_utils.js";
import { anchorIn } from "./claim-overlays.js";
import { t } from "./i18n.js";
import { groupOf } from "./present.js";

const SVG = "http://www.w3.org/2000/svg";
const STATE_WORD = {
  supported: "holds", not_supported: "fails", not_checkable: "cannot be checked",
  no_evidence_graph: "has no evidence", declared_exception: "declared by hand",
};
/** A support's state now (present.js); a citation or a file keeps the record's. */
const NOW = { verified: "supported", changed: "not_supported", failed: "not_supported",
  exception: "declared_exception" };
function withPresent(list) {
  return list.map((support) => {
    // A failure found when the paper was made is not undone by a check.
    if (support.state === "not_supported") return support;
    const group = support.kind === "claim" ? groupOf(support.id) : null;
    return group ? { ...support, state: NOW[group] ?? "not_checkable" } : support;
  });
}
/** How long the spines stay after the pointer leaves, so it can reach a marker. */
const LINGER_MS = 600;

export function bindClaimSupports(rootEl, viewer, apiBase) {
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

  fetch(withBundleContext(apiBase + "claim-supports"), { credentials: "same-origin" })
    .then((response) => (response.ok ? response.json() : { supports: {} }))
    .then((data) => { supports = data?.supports || {}; })
    .catch(() => { supports = {}; })
    .finally(() => { window.__lpSupportsReady = true; });

  pdf.addEventListener("pointerover", (event) => {
    if (event.pointerType === "touch") return; // a tap selects (below)
    const id = event.target.closest?.(".lp-rich-overlay")?.dataset.overlayId;
    if (id && supports[id]) {
      clearTimeout(leaving);
      show(id);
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
      show(pinned);
      setTimeout(redraw, 350); // a phone's evidence sheet opens and the paper shrinks
    } else if (shown) clear();
  });
  pane.addEventListener("scroll", redraw, { passive: true });
  window.addEventListener("resize", redraw);
  // The PDF gives way to the HTML view, or comes back: the spines go with it.
  new ResizeObserver(redraw).observe(pane);

  function schedule() {
    clearTimeout(leaving);
    leaving = setTimeout(() => { if (pinned) show(pinned); else clear(); }, LINGER_MS);
  }
  function redraw() {
    if (!shown) return;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => shown && draw(shown));
  }
  function show(id) {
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
    Object.assign(layer.style, { left: view.left + "px", top: view.top + "px",
      width: view.width + "px", height: view.height + "px" });
    svg.setAttribute("viewBox", `0 0 ${view.width} ${view.height}`);
    const start = centre(from, view);
    const away = new Map();
    const unmarked = [];
    const list = withPresent(supports[id]);
    for (const support of list) {
      if (support.kind !== "claim") { unmarked.push(support); continue; }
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
    return [...pdf.querySelectorAll(`.lp-rich-overlay[data-overlay-id="${CSS.escape(id)}"]`)]
      .filter((mark) => {
        const box = mark.getBoundingClientRect();
        return box.height > 0 && box.bottom > view.top && box.top < view.bottom;
      });
  }
  function pageOf(id) {
    const claim = viewer.claims.find((item) => item.claim_id === id);
    // Its page in the shown document (main text or supplement); a support
    // printed only in the other document has no marker here.
    const anchor = anchorIn(claim, viewer.docType ?? "manuscript");
    return Number.isInteger(anchor?.page) ? anchor.page : null;
  }
  function line(a, b, support, dashed = false) {
    const element = document.createElementNS(SVG, "line");
    element.setAttribute("x1", a.x); element.setAttribute("y1", a.y);
    element.setAttribute("x2", b.x); element.setAttribute("y2", b.y);
    element.dataset.support = support.id;
    element.dataset.state = support.state || "unknown";
    if (dashed) element.classList.add("lp-support-away");
    svg.append(element);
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
      chip.textContent = list.length > 1 ? `p. ${page} ×${list.length}` : `p. ${page}`;
      chip.title = list.map((s) => `${s.id} ${STATE_WORD[s.state] ? t(STATE_WORD[s.state]) : ""}`.trim()).join(", ");
      const x = Math.min(view.width - 64, Math.max(8, start.x - 24 + lanes[side] * 68));
      chip.style.left = x + "px";
      lanes[side] += 1;
      // The layer lets the pointer through; a marker holds the spines while
      // the pointer is on it, so it can be clicked.
      chip.addEventListener("pointerenter", () => clearTimeout(leaving));
      chip.addEventListener("pointerleave", () => { if (!pinned) schedule(); });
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
      unmarked.length && t("not marked in the paper: {names}", { names: unmarked.map((s) => s.id).join(", ") }),
    ].filter(Boolean).join(" · ");
  }
  /** Whole, inside the pane, and clear of every line of the sentence. */
  function placeTip(marks, view) {
    const boxes = marks.map((mark) => mark.getBoundingClientRect());
    const top = Math.min(...boxes.map((box) => box.top)) - view.top;
    const bottom = Math.max(...boxes.map((box) => box.bottom)) - view.top;
    tip.style.left = "0px"; // measured at its full width
    const left = Math.min(view.width - tip.offsetWidth - 4, boxes[0].left - view.left);
    tip.style.left = Math.max(4, left) + "px";
    tip.style.top = (top > tip.offsetHeight + 12 ? top - tip.offsetHeight - 8 : bottom + 8) + "px";
  }
}

function centre(element, view) {
  const box = element.getBoundingClientRect();
  return { x: box.left + box.width / 2 - view.left, y: box.top + box.height / 2 - view.top };
}
/** The point of *element*'s box nearest the line's start: lines meet edges, not centres. */
function nearest(element, start, view) {
  const box = element.getBoundingClientRect();
  return {
    x: Math.max(box.left - view.left, Math.min(start.x, box.right - view.left)),
    y: Math.max(box.top - view.top, Math.min(start.y, box.bottom - view.top)),
  };
}
