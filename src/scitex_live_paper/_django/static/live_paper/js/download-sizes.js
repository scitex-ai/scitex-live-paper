// The download button and menu show how big each download is.
//
// At load the reader asks `api/download-sizes` for the PDF's size (a file on
// the server: exact) and shows it on the button and beside the
// highlighted-PDF exports (made in the browser from the PDF: about its size,
// shown with "≈"). The one-file HTML and the evidence bundle are generated:
// when the menu is first opened the reader asks again with `generated=1`, the
// server builds them once (or takes them from its snapshot cache, where the
// download itself will find them) and their exact sizes replace "calculating…"; the menu stays usable meanwhile.
// Vanilla ES module.

const UNITS = ["B", "KB", "MB", "GB"];

/** 2_147_483 -> "2.1 MB" (powers of 1000; one decimal from KB up). */
export function formatBytes(bytes) {
  let value = Number(bytes);
  let unit = 0;
  while (value >= 1000 && unit < UNITS.length - 1) {
    value /= 1000;
    unit += 1;
  }
  return unit === 0 ? `${value} B` : `${value.toFixed(1)} ${UNITS[unit]}`;
}

function show(box, key, size) {
  for (const label of box.querySelectorAll(`[data-size-for="${key}"]`)) {
    label.textContent = size ? (size.exact ? "" : "≈ ") + formatBytes(size.bytes) : "";
    label.hidden = !size;
  }
}

/** Bind the sizes to the download controls in *rootEl*; *url* is `api/download-sizes`. */
export function bindDownloadSizes(rootEl, url) {
  const box = rootEl.querySelector(".lp-pdf-download");
  if (!box || !url) return;
  const ask = (generated) => {
    const target = new URL(url, location.href);
    if (generated) target.searchParams.set("generated", "1");
    return fetch(target, { credentials: "same-origin" }).then((response) => {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    });
  };
  const files = (sizes) => {
    show(box, "pdf", sizes.pdf);
    show(box, "pdf_exports", sizes.pdf_exports);
  };
  ask(false).then(files).catch(() => {});
  const menu = box.querySelector("details");
  let asked = false;
  menu?.addEventListener("toggle", () => {
    if (!menu.open || asked) return;
    asked = true;
    for (const key of ["html", "zip"]) {
      for (const label of box.querySelectorAll(`[data-size-for="${key}"]`)) {
        label.textContent = "calculating…";
        label.title = "Working out the size";
        label.hidden = false;
      }
    }
    ask(true)
      .then((sizes) => {
        files(sizes);
        show(box, "html", sizes.html);
        show(box, "zip", sizes.zip);
      })
      .catch(() => {
        // No size is better than a wrong one; the downloads still work.
        show(box, "html", null);
        show(box, "zip", null);
        asked = false;
      })
      .finally(() => {
        for (const label of box.querySelectorAll('[data-size-for="html"], [data-size-for="zip"]')) {
          label.removeAttribute("title");
        }
      });
  });
}
