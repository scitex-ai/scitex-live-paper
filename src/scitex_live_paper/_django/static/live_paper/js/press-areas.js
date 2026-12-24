/**
 * How far a mark on the PDF may be pressed beside its own text.
 *
 * A mark's press area reaches a few pixels past the text, so a finger finds it.
 * On a phone the lines of a paper are closer than that: a tap on one number
 * would open the number of the next line. Each area therefore ends at the
 * middle of the space between two neighbours (`--lp-room-*`, in claim-marks.css
 * and viewer.css).
 */
const MARKS = '.lp-rich-overlay[data-appearance="highlight"], [data-stx-pdf-layer="links"] > a[data-citation-key]';
const OVERLAYS = ".lp-rich-overlays";
/** The farthest an area reaches in either style sheet; marks further apart cannot meet. */
const REACH = 8;

/**
 * Half the space from each box to its nearest neighbours: `{top, right, bottom,
 * left}` per box, Infinity where nobody is near. Boxes of close lines can
 * overlap a little: then there is no space to share (0). A box that holds the
 * middle of another (a number inside a marked sentence) does not limit it.
 */
export function roomBetween(boxes, reach = REACH) {
  const room = boxes.map(() => ({ top: Infinity, right: Infinity, bottom: Infinity, left: Infinity }));
  const middle = (box, start, end) => (box[start] + box[end]) / 2;
  // b follows a: neither holds the other's middle.
  const follows = (a, b, start, end) => middle(b, start, end) > a[end] && middle(a, start, end) < b[start];
  const share = (space) => Math.max(0, space / 2);
  boxes.forEach((a, i) => boxes.forEach((b, j) => {
    if (i === j) return;
    const below = b.top - a.bottom;
    const beside = b.left - a.right;
    if (below < 2 * reach && follows(a, b, "top", "bottom") &&
        a.left - reach < b.right + reach && b.left - reach < a.right + reach) {
      room[i].bottom = Math.min(room[i].bottom, share(below));
      room[j].top = Math.min(room[j].top, share(below));
    } else if (beside < 2 * reach && follows(a, b, "left", "right") && a.top < b.bottom && b.top < a.bottom) {
      room[i].right = Math.min(room[i].right, share(beside));
      room[j].left = Math.min(room[j].left, share(beside));
    }
  }));
  return room;
}

function fit(page) {
  const marks = [...page.querySelectorAll(MARKS)];
  const room = roomBetween(marks.map((mark) => mark.getBoundingClientRect()));
  marks.forEach((mark, i) => {
    for (const [side, space] of Object.entries(room[i])) {
      if (space < REACH) mark.style.setProperty(`--lp-room-${side}`, `${space}px`);
      else mark.style.removeProperty(`--lp-room-${side}`);
    }
  });
}

/** Fit the press areas whenever a page's marks are drawn; returns the way to stop. */
export function bindPressAreas(container, pageSelector) {
  const waiting = new Set();
  const observer = new MutationObserver((records) => {
    for (const record of records) {
      const drawn = record.type === "attributes"
        || [...record.addedNodes].some((node) => node instanceof Element && node.matches(OVERLAYS));
      const page = drawn && record.target.closest(pageSelector);
      if (!page) continue;
      if (!waiting.size) {
        requestAnimationFrame(() => {
          const pages = [...waiting];
          waiting.clear();
          pages.forEach(fit);
        });
      }
      waiting.add(page);
    }
  });
  observer.observe(container, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-citation-key"] });
  return () => observer.disconnect();
}
