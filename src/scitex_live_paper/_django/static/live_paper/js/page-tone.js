// Whether a page of a PDF is dark in the file itself. The dark reader inverts
// a paper's pages; a page that is dark already would turn light, and its white
// figures black, so it is shown as the file has it. Vanilla ES module.

const GRID = 40;
const DARK = 100; // of 255
const SHARE = 0.8;

/** The page's paper is dark: nearly all of its outermost edge is. */
export function isDarkPage(canvas) {
  const small = document.createElement("canvas");
  small.width = small.height = GRID;
  const context = small.getContext("2d", { willReadFrequently: true });
  if (!context || !canvas.width || !canvas.height) return false;
  context.drawImage(canvas, 0, 0, GRID, GRID);
  const { data } = context.getImageData(0, 0, GRID, GRID);
  let edge = 0;
  let dark = 0;
  for (let y = 0; y < GRID; y += 1) {
    for (let x = 0; x < GRID; x += 1) {
      if (x && y && x < GRID - 1 && y < GRID - 1) continue;
      const at = (y * GRID + x) * 4;
      edge += 1;
      if (0.299 * data[at] + 0.587 * data[at + 1] + 0.114 * data[at + 2] < DARK) dark += 1;
    }
  }
  return dark / edge > SHARE;
}
