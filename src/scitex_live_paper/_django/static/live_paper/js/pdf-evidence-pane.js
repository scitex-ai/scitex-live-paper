/** Keep the short PDF preview separate from the details opened by a press. */
import { createOverlayPreview } from "./pdf-provider.js";

const CLAIM = ".lp-rich-overlay";
const CITATION = '[data-stx-pdf-layer="links"] > a[data-citation-key]';
const SOURCE_MARK = CLAIM + ", " + CITATION;
const PREVIEW_DELAY = 250;

export function bindEvidencePane(container, evidenceFor) {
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
