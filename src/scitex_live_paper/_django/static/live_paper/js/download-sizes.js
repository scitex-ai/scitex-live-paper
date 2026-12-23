// The download button and menu show how big each download is.
//
// At load the reader asks `api/download-sizes` for the PDF's size (a file on
// the server: exact) and shows it on the button and beside the
// highlighted-PDF exports (made in the browser from the PDF: about its size,
// shown with "≈"). The one-file HTML and the evidence bundle are generated:
// when the menu is first opened the reader asks each download's own link with
// `measure=1`; the server builds that very file once (or takes it from its
// snapshot cache, where the download itself will find it) and its exact size
// replaces "calculating…". The menu stays usable meanwhile.
// Vanilla ES module.

import { t } from "./i18n.js";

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
  const ask = (href, measure) => {
    const target = new URL(href, location.href);
    if (measure) target.searchParams.set("measure", "1");
    return fetch(target, { credentials: "same-origin" }).then((response) => {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    });
  };
  ask(url, false)
    .then((sizes) => {
      show(box, "pdf", sizes.pdf);
      show(box, "pdf_exports", sizes.pdf_exports);
    })
    .catch(() => {});
  // A generated download is sized by its own endpoint with the very request
  // the download sends (`?measure=1`): the size is that file's, byte for byte.
  const generated = {
    html: box.querySelector("[data-single-file-download]"),
    zip: box.querySelector("[data-bundle-download]"),
  };
  const menu = box.querySelector("details");
  let asked = false;
  menu?.addEventListener("toggle", () => {
    if (!menu.open || asked) return;
    asked = true;
    for (const [key, link] of Object.entries(generated)) {
      if (!link?.href || link.hidden) continue;
      const labels = box.querySelectorAll(`[data-size-for="${key}"]`);
      for (const label of labels) {
        label.textContent = t("calculating…");
        label.title = t("Working out the size");
        label.hidden = false;
      }
      ask(link.href, true)
        .then((size) => show(box, key, size))
        // No size is better than a wrong one; the download still works.
        .catch(() => show(box, key, null))
        .finally(() => labels.forEach((label) => label.removeAttribute("title")));
    }
  });
}
