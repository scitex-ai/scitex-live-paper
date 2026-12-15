// The host's immersive contract: `data-stx-immersive` on <html> asks the host
// page (the hub, the SDK's app header) to hide its own chrome -- header, dock,
// launcher -- so the paper gets the screen. Live Paper never touches the
// host's elements; it only sets the attribute (scitex-sdk documents the
// contract). Its value lists why, space-separated:
//   full   -- the reader's full-screen view is open (pdf-enlarge.js);
//   scroll -- on a phone, the reader scrolled the paper down; scrolling up, or
//             a tap at the top edge of the screen, brings the chrome back.
// Vanilla ES module.

export const IMMERSIVE = "data-stx-immersive";

const reasons = new Set();

/** Add or remove one reason; the attribute is present while any remains. */
export function setImmersive(reason, on) {
  if (on) reasons.add(reason);
  else reasons.delete(reason);
  const root = document.documentElement;
  if (reasons.size) root.setAttribute(IMMERSIVE, [...reasons].sort().join(" "));
  else root.removeAttribute(IMMERSIVE);
}

/** Scroll distance (px) in one direction before the chrome hides or returns. */
const TRAVEL = 24;
/** Near the top of the paper the chrome always shows. */
const TOP = 80;
/** A tap this close to the top edge of the screen brings the chrome back. */
const EDGE = 32;

/**
 * On a phone (a touch screen and the reader's narrow layout), scrolling the
 * paper down hides the host's chrome; scrolling up, reaching the top, or a tap
 * at the top edge of the screen shows it again. Desktop is unchanged.
 */
export function bindScrollImmersive(rootEl, isNarrow) {
  const paper = rootEl.querySelector(".lp-reader-document");
  if (!paper) return () => {};
  const phone = () => matchMedia("(pointer: coarse)").matches && isNarrow();
  const listeners = new AbortController();
  const { signal } = listeners;
  let last = paper.scrollTop;
  let travel = 0; // px moved in the current direction
  let hidden = false;
  const show = (hide) => {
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
      show(false);
      return;
    }
    // At the end of the paper, hiding the chrome makes the paper taller, and
    // the browser pulls its scroll position back by as much: that is not the
    // reader scrolling up, and taking it as one would show the chrome again
    // (and hide it again, without end). A real scroll up leaves the end.
    if (delta < 0 && top >= paper.scrollHeight - paper.clientHeight - 1) return;
    if (Math.sign(delta) !== Math.sign(travel)) travel = 0;
    travel += delta;
    if (travel > TRAVEL) show(true);
    else if (travel < -TRAVEL) show(false);
  }, { passive: true, signal });
  window.addEventListener("pointerdown", (event) => {
    // A control at the top edge (the Main / Supplementary switch) takes the
    // tap itself: bringing the chrome back would move it from under the finger.
    if (event.target.closest?.("button, a[href], input, select, summary, [role='tab']")) return;
    if (hidden && event.clientY <= EDGE) show(false);
  }, { capture: true, signal });
  return () => {
    show(false);
    listeners.abort();
  };
}
